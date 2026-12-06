from decimal import Decimal, ROUND_HALF_UP

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import filters, generics, pagination, status
from rest_framework.response import Response
from rest_framework.views import APIView

from account_mm_create_fee.models import CreateFee, FeeStructureItem
from account_mm_std_stipent.models import Stipend        # আপনার stipend app-এর আসল path দিন
from accounts_mm_fee_type.models import FeeHead
from apps.students.models import Student
from .models import FeeCollection, FeeCollectionItem
from .serializers import CollectFeeSerializer, FeeCollectionSerializer

TWO = Decimal('0.01')


class FeePagination(pagination.PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 100


class CollectError(Exception):
    def __init__(self, message, field='error'):
        super().__init__(message)
        self.message, self.field = message, field


def _student_info(student):
    return {
        'id': student.id,
        'admission_number': student.admission_number,
        'name': getattr(student, 'full_name', str(student)),
        'class': student.class_name_static.name if student.class_name_static else '',
        'section': student.section_static.name if student.section_static else '',
    }


def _root_finder():
    parent = dict(FeeHead.objects.values_list('id', 'parent_id'))

    def root(head_id):
        while parent.get(head_id):
            head_id = parent[head_id]
        return head_id
    return root


def get_student_due(student, on_date=None):
    """ছাত্রের বাকি fee, stipend বাদ দিয়ে দেওয়ার টাকা, আর শেষ তারিখ।"""
    today = on_date or timezone.localdate()

    scope = Q(applies_to='student', students=student)
    if student.class_name_static_id and student.section_static_id:
        scope |= Q(
            applies_to='class',
            academic_class_id=student.class_name_static_id,
            sections__id=student.section_static_id,
        )
    structures = CreateFee.objects.filter(is_active=True).filter(scope).distinct()

    items = (
        FeeStructureItem.objects.filter(structure__in=structures)
        .select_related('structure', 'structure__fee_head', 'fee_head')
        .order_by('structure__valid_until', 'structure_id', 'fee_head__order', 'fee_head_id')
    )

    stipends = []
    for s in (
        Stipend.objects.filter(student=student, is_active=True, start_date__lte=today)
        .filter(Q(end_date__isnull=True) | Q(end_date__gte=today))
        .prefetch_related('fee_heads')
    ):
        stipends.append((s.apply_to_all, {h.id for h in s.fee_heads.all()}, s.percentage))

    def percent_for(root_id):
        best = Decimal('0')
        for all_fee, head_ids, pct in stipends:
            if (all_fee or root_id in head_ids) and pct > best:
                best = pct
        return best

    root = _root_finder()
    paid_ids = set(
        FeeCollectionItem.objects.filter(student=student).values_list('structure_item_id', flat=True)
    )

    rows = []
    for it in items:
        if it.id in paid_ids:
            continue
        st = it.structure
        pct = percent_for(root(it.fee_head_id))
        discount = (it.amount * pct / 100).quantize(TWO, rounding=ROUND_HALF_UP)
        payable = it.amount - discount
        if payable <= 0:          # পুরো ছাড় (free), due এ আসবে না
            continue
        head, top = it.fee_head, st.fee_head
        rows.append({
            'item_id': it.id,
            'structure_id': st.id,
            'fee_name': head.name if head.id == top.id else f"{top.name} > {head.name}",
            'amount': it.amount,
            'stipend_percent': pct,
            'discount_amount': discount,
            'payable': payable,
            'valid_from': st.valid_from,
            'due_date': st.valid_until,
            'status': 'overdue' if today > st.valid_until else ('upcoming' if today < st.valid_from else 'due'),
        })

    summary = {
        'count': len(rows),
        'total_amount': sum((r['amount'] for r in rows), Decimal('0')),
        'total_discount': sum((r['discount_amount'] for r in rows), Decimal('0')),
        'total_payable': sum((r['payable'] for r in rows), Decimal('0')),
        'overdue_count': sum(1 for r in rows if r['status'] == 'overdue'),
        'next_due_date': min((r['due_date'] for r in rows), default=None),
    }
    return {'items': rows, 'summary': summary}


@transaction.atomic
def collect_items(student_id, item_ids, method, payment_date, transaction_id=None, notes=''):
    student = Student.objects.select_for_update().filter(pk=student_id).first()
    if not student:
        raise CollectError('ছাত্র পাওয়া যায়নি।')

    due_rows = {r['item_id']: r for r in get_student_due(student, payment_date)['items']}
    invalid = [i for i in item_ids if i not in due_rows]
    if invalid:
        raise CollectError(
            f"এই fee গুলো এই ছাত্রের due না, বা আগেই নেওয়া হয়েছে: {invalid}", 'items'
        )

    chosen = [due_rows[i] for i in item_ids]
    collection = FeeCollection.objects.create(
        student=student,
        total_amount=sum((r['amount'] for r in chosen), Decimal('0')),
        discount_amount=sum((r['discount_amount'] for r in chosen), Decimal('0')),
        final_amount=sum((r['payable'] for r in chosen), Decimal('0')),
        payment_method=method,
        transaction_id=transaction_id,
        payment_date=payment_date,
        notes=notes,
        status='paid',
    )
    FeeCollectionItem.objects.bulk_create([
        FeeCollectionItem(
            collection=collection, student=student, structure_item_id=r['item_id'],
            fee_amount=r['amount'], stipend_percent=r['stipend_percent'],
            discount_amount=r['discount_amount'], amount=r['payable'],
        )
        for r in chosen
    ])
    return collection


class StudentFeeSearchView(APIView):
    """ছাত্রের due: কোন fee, stipend বাদ দিয়ে কত দিতে হবে, শেষ তারিখ কবে।"""

    @swagger_auto_schema(manual_parameters=[
        openapi.Parameter('student_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER),
        openapi.Parameter('admission_number', openapi.IN_QUERY, type=openapi.TYPE_STRING),
    ])
    def get(self, request):
        sid = request.query_params.get('student_id')
        adm = request.query_params.get('admission_number')
        if not sid and not adm:
            return Response({'error': 'student_id বা admission_number দিতে হবে।'}, status=400)
        qs = Student.objects.select_related('class_name_static', 'section_static')
        student = qs.filter(id=sid).first() if sid else qs.filter(admission_number=adm).first()
        if not student:
            return Response({'error': 'ছাত্র পাওয়া যায়নি।'}, status=404)

        return Response({'student': _student_info(student), **get_student_due(student)})


class CollectFeeView(APIView):
    """নির্বাচিত fee গুলোর টাকা হাতে/মোবাইল ব্যাংকিংয়ে নেওয়া।"""

    @swagger_auto_schema(request_body=CollectFeeSerializer, responses={201: FeeCollectionSerializer})
    def post(self, request):
        ser = CollectFeeSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        try:
            collection = collect_items(
                d['student'], d['items'], d['payment_method'], d['payment_date'],
                d['transaction_id'], d.get('notes', ''),
            )
        except CollectError as e:
            return Response({e.field: e.message}, status=404 if e.field == 'error' else 400)
        except IntegrityError:
            return Response(
                {'error': 'এই fee আগেই নেওয়া হয়েছে বা transaction ID আগে ব্যবহার হয়েছে। আবার due দেখে নিন।'},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(FeeCollectionSerializer(collection).data, status=status.HTTP_201_CREATED)


_COLLECTION_PREFETCH = ('items__structure_item__structure__fee_head', 'items__structure_item__fee_head')


class FeeCollectionListView(generics.ListAPIView):
    serializer_class = FeeCollectionSerializer
    pagination_class = FeePagination
    filter_backends = [filters.SearchFilter]
    search_fields = [
        'student__first_name', 'student__last_name', 'student__admission_number',
        'admission__student_name_english', 'admission__application_number',   # নতুন
        'transaction_id',
    ]

    def get_queryset(self):
        qs = FeeCollection.objects.select_related('student', 'admission').prefetch_related(*_COLLECTION_PREFETCH)
        p = self.request.query_params
        if p.get('student'):
            qs = qs.filter(student_id=p['student'])
        if p.get('admission'):                                               # নতুন
            qs = qs.filter(admission_id=p['admission'])
        if p.get('class_name'):
            qs = qs.filter(
                Q(student__class_name_static=p['class_name']) | Q(admission__desired_class=p['class_name'])
            )
        if p.get('method'):
            qs = qs.filter(payment_method=p['method'])
        if p.get('from_date'):
            qs = qs.filter(payment_date__gte=p['from_date'])
        if p.get('to_date'):
            qs = qs.filter(payment_date__lte=p['to_date'])
        return qs


class FeeCollectionDetailView(generics.RetrieveAPIView):
    queryset = FeeCollection.objects.select_related('student', 'admission').prefetch_related(*_COLLECTION_PREFETCH)
    serializer_class = FeeCollectionSerializer
