import hmac
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.db import IntegrityError
from django.utils import timezone
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from .admission_service import collect_admission_items, get_admission_due
from account_mm_collect_fee.models import FeeCollection
from account_mm_collect_fee.views import CollectError, collect_items, get_student_due
from apps.students.models import Student
from apps.admissions.models import StudentAdmission

from . import mapping as M
from .models import BkashLog

C = M.CODES

# Swagger এ টেস্ট করার জন্য: API key দেওয়ার ঘর
_KEY_HEADER = openapi.Parameter(
    'X-Api-Key', openapi.IN_HEADER, type=openapi.TYPE_STRING, required=True,
    description='settings এর BKASH_BILLER_API_KEY এর মান',
)
_STR = openapi.TYPE_STRING


class Reject(Exception):
    def __init__(self, code, message, http=200):
        self.code, self.message, self.http = C[code], message, http


def _client_ip(request):
    fwd = request.META.get('HTTP_X_FORWARDED_FOR')
    return (fwd.split(',')[0].strip() if fwd else request.META.get('REMOTE_ADDR')) or None


def _check_auth(request):
    key = getattr(settings, 'BKASH_BILLER_API_KEY', '')
    sent = request.headers.get('X-Api-Key', '')
    if not key or not hmac.compare_digest(sent.encode(), key.encode()):
        raise Reject('UNAUTHORIZED', 'Unauthorized', 401)
    allowed = getattr(settings, 'BKASH_BILLER_ALLOWED_IPS', [])
    if allowed and _client_ip(request) not in allowed:
        raise Reject('UNAUTHORIZED', 'IP not allowed', 403)


def _resolve(ref):
    """('admission', obj) বা ('student', obj)। APP দিয়ে শুরু হলে আবেদনকারী।"""
    ref = (ref or '').strip()
    if not ref:
        raise Reject('BAD_REQUEST', 'ID দিতে হবে।')
    if ref.upper().startswith(M.APPLICATION_PREFIX):
        obj = StudentAdmission.objects.select_related('desired_class').filter(application_number__iexact=ref).first()
        kind = 'admission'
    else:
        # Student ID = ছাত্র তৈরি হলে যে নম্বর (id) পাওয়া যায়। শুধু সংখ্যা।
        # (admission_number বছর অনুযায়ী ডুপ্লিকেট হতে পারে, তাই সেটা ধরা হয়নি)
        obj = None
        if ref.isdigit():
            obj = Student.objects.select_related('class_name_static', 'section_static').filter(pk=int(ref)).first()
        kind = 'student'
    if not obj:
        raise Reject('NOT_FOUND', 'ID পাওয়া যায়নি।')
    return kind, obj


def _due(kind, obj, today=None):
    """শুধু শুরু হয়ে যাওয়া fee (upcoming বাদ)। ফেরত: (rows, total)।"""
    if kind == 'admission':
        if obj.admission_status == 'rejected':
            raise Reject('NOT_ELIGIBLE', 'এই আবেদন বাতিল হয়েছে।')
        data = get_admission_due(obj, today)
    else:
        data = get_student_due(obj, today)
    rows = [r for r in data['items'] if r['status'] != 'upcoming']
    if not rows:
        raise Reject('NO_DUE', 'কোনো বকেয়া নেই।')
    return rows, sum((r['payable'] for r in rows), Decimal('0'))


def _profile(kind, obj):
    if kind == 'admission':
        return obj.application_number, obj.student_name_english, obj.desired_class.name
    return (str(obj.pk), getattr(obj, 'full_name', str(obj)),
            obj.class_name_static.name if obj.class_name_static else '')


def _ok(**kw):
    return {M.OUT_STATUS: M.SUCCESS, M.OUT_CODE: C['OK'], M.OUT_MESSAGE: 'OK', **kw}


class BaseBkashView(APIView):
    authentication_classes = []
    permission_classes = []
    endpoint = ''

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        http, body = 200, None
        try:
            _check_auth(request)
            body = self.handle(data)
        except Reject as e:
            http = e.http
            body = {M.OUT_STATUS: M.FAILED, M.OUT_CODE: e.code, M.OUT_MESSAGE: e.message}
        except Exception:
            http = 500
            body = {M.OUT_STATUS: M.FAILED, M.OUT_CODE: C['SERVER_ERROR'], M.OUT_MESSAGE: 'Server error'}
            BkashLog.objects.create(endpoint=self.endpoint, request_body=data, response_body=body,
                                    http_status=500, ip=_client_ip(request),
                                    biller_ref=str(data.get(M.IN_REF, ''))[:100],
                                    trx_id=str(data.get(M.IN_TRX, ''))[:100])
            raise
        BkashLog.objects.create(
            endpoint=self.endpoint, request_body=data, response_body=body, http_status=http,
            ip=_client_ip(request), biller_ref=str(data.get(M.IN_REF, ''))[:100],
            trx_id=str(data.get(M.IN_TRX, ''))[:100],
        )
        return Response(body, status=http)


class InquiryView(BaseBkashView):
    endpoint = 'inquiry'

    @swagger_auto_schema(
        manual_parameters=[_KEY_HEADER],
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT, required=[M.IN_REF],
            properties={M.IN_REF: openapi.Schema(type=_STR, description='Student ID বা Application ID (যেমন APP26A0012)')},
        ),
    )
    def post(self, request):
        return super().post(request)

    def handle(self, data):
        kind, obj = _resolve(data.get(M.IN_REF))
        ref, name, klass = _profile(kind, obj)
        try:
            rows, total = _due(kind, obj)
        except Reject as e:
            if e.code != C['NO_DUE']:
                raise
            # বকেয়া না থাকলে error না, amount 0 দেখাবে
            return _ok(**{
                M.OUT_REF: ref, M.OUT_NAME: name, M.OUT_CLASS: klass,
                M.OUT_DESC: 'কোনো বকেয়া নেই', M.OUT_AMOUNT: '0.00', 'items': [],
            })
        # কোন ফি-র জন্য কত টাকা, তার ভাগ
        items = [{
            'feeName': r['fee_name'],
            'amount': str(r['amount']),
            'discount': str(r['discount_amount']),
            'payable': str(r['payable']),
            'dueDate': r['due_date'].isoformat(),
            'status': r['status'],          # due অথবা overdue
        } for r in rows]
        return _ok(**{
            M.OUT_REF: ref, M.OUT_NAME: name, M.OUT_CLASS: klass,
            M.OUT_DESC: ', '.join(f"{r['fee_name']}: {r['payable']}" for r in rows),
            M.OUT_AMOUNT: str(total),
            'items': items,
        })


class PaymentView(BaseBkashView):
    endpoint = 'payment'

    @swagger_auto_schema(
        manual_parameters=[_KEY_HEADER],
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT, required=[M.IN_REF, M.IN_TRX, M.IN_AMOUNT],
            properties={
                M.IN_REF: openapi.Schema(type=_STR, description='Student ID বা Application ID'),
                M.IN_TRX: openapi.Schema(type=_STR, description='বিকাশের trxID (প্রতিবার আলাদা)'),
                M.IN_AMOUNT: openapi.Schema(type=_STR, description='মোট বকেয়া, যেমন 5000.00'),
            },
        ),
    )
    def post(self, request):
        return super().post(request)

    def handle(self, data):
        trx = str(data.get(M.IN_TRX) or '').strip()
        if not trx:
            raise Reject('BAD_REQUEST', 'trxID দিতে হবে।')
        try:
            amount = Decimal(str(data.get(M.IN_AMOUNT)))
        except (InvalidOperation, TypeError):
            raise Reject('BAD_REQUEST', 'amount ঠিক নয়।')
        kind, obj = _resolve(data.get(M.IN_REF))
        ref, name, klass = _profile(kind, obj)

        # একই trxID আবার এলে (retry): আগের ফলাফলই ফেরত
        prev = FeeCollection.objects.filter(transaction_id=trx).first()
        if prev:
            same = (prev.student_id == obj.pk) if kind == 'student' else (prev.admission_id == obj.pk)
            if same and prev.final_amount == amount:
                return _ok(**{M.OUT_REF: ref, M.OUT_TRX: trx, M.OUT_AMOUNT: str(prev.final_amount)})
            raise Reject('DUPLICATE_TRX', 'এই trxID আগেই ব্যবহার হয়েছে।')

        today = timezone.localdate()
        rows, total = _due(kind, obj, today)
        if amount != total:
            raise Reject('AMOUNT_MISMATCH', f'amount মেলেনি। বকেয়া {total}।')

        item_ids = [r['item_id'] for r in rows]
        try:
            if kind == 'admission':
                col = collect_admission_items(obj.pk, item_ids, 'mobile_banking', today, trx, 'bKash Education Fee')
            else:
                col = collect_items(obj.pk, item_ids, 'mobile_banking', today, trx, 'bKash Education Fee')
        except CollectError as e:
            raise Reject('NO_DUE', e.message)
        except IntegrityError:
            raise Reject('DUPLICATE_TRX', 'এই fee বা trxID আগেই নেওয়া হয়েছে।')
        return _ok(**{M.OUT_REF: ref, M.OUT_TRX: trx, M.OUT_AMOUNT: str(col.final_amount)})


class TsqView(BaseBkashView):
    """Transaction Status Query: trxID দিলে ওই পেমেন্ট আমাদের এখানে জমা হয়েছে কি না জানায়। কিছু বদলায় না।"""
    endpoint = 'tsq'

    @swagger_auto_schema(
        manual_parameters=[_KEY_HEADER],
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT, required=[M.IN_TRX],
            properties={
                M.IN_TRX: openapi.Schema(type=_STR, description='বিকাশের trxID'),
                M.IN_REF: openapi.Schema(type=_STR, description='চাইলে: Student ID বা Application ID (মিলিয়ে দেখার জন্য)'),
            },
        ),
    )
    def post(self, request):
        return super().post(request)

    def handle(self, data):
        trx = str(data.get(M.IN_TRX) or '').strip()
        if not trx:
            raise Reject('BAD_REQUEST', 'trxID দিতে হবে।')
        col = (FeeCollection.objects.select_related('student', 'admission')
               .filter(transaction_id=trx).first())
        if not col:
            raise Reject('TRX_NOT_FOUND', 'এই trxID এর কোনো পেমেন্ট পাওয়া যায়নি।')
        ref = str(col.student_id) if col.student_id else col.admission.application_number
        given = str(data.get(M.IN_REF) or '').strip()
        if given and given.upper() != str(ref).upper():
            raise Reject('TRX_NOT_FOUND', 'এই trxID এই ID এর জন্য পাওয়া যায়নি।')
        return _ok(**{
            M.OUT_REF: ref, M.OUT_TRX: trx, M.OUT_AMOUNT: str(col.final_amount),
            'paymentStatus': 'paid',
            'paymentDate': col.payment_date.isoformat(),
        })


class DueView(BaseBkashView):
    """GET: ID দিলে ফি-র তালিকা দেখা (নিজেদের যাচাইয়ের জন্য)। Inquiry এর একই হিসাব।"""
    endpoint = 'due'
    http_method_names = ['get', 'options']
    handle = InquiryView.handle

    @swagger_auto_schema(
        manual_parameters=[
            _KEY_HEADER,
            openapi.Parameter(M.IN_REF, openapi.IN_QUERY, type=_STR, required=True,
                              description='Student ID (ছাত্রের id নম্বর) বা Application ID (APP...)'),
        ],
    )
    def get(self, request):
        data = {M.IN_REF: request.query_params.get(M.IN_REF, '')}
        try:
            _check_auth(request)
            body, http = self.handle(data), 200
        except Reject as e:
            body = {M.OUT_STATUS: M.FAILED, M.OUT_CODE: e.code, M.OUT_MESSAGE: e.message}
            http = e.http
        return Response(body, status=http)