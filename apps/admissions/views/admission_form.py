from rest_framework import viewsets, filters, status
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.decorators import action
from rest_framework.response import Response
from apps.admissions.models import StudentAdmission
from apps.admissions.serializers.form_serializers import StudentAdmissionSerializer,ChangeStatusSerializer
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from apps.common.pagination.standard_pagination import StandardPagination
from decimal import Decimal
from html import escape
from django.http import HttpResponse
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView
from account_mm_collect_fee.models import FeeCollectionItem
from account_mm_create_fee.models import FeeStructureItem
from admission_mm_window.models import AdmissionWindow   # <-- নতুন: আবেদনের সময়


# ===== স্লিপ ও কপির HTML =====
# বিকাশ মার্চেন্ট নম্বর (বদলাতে হলে শুধু এখানে)
BKASH_MERCHANT_NUMBER = '01327884438'


def _fee_rows(admission):
    """এই আবেদনকারীর class এর সক্রিয় admission fee; যেগুলো আগেই নেওয়া হয়েছে সেগুলো বাদ।"""
    items = (
        FeeStructureItem.objects
        .filter(structure__is_active=True, structure__applies_to='admission',
                structure__academic_class_id=admission.desired_class_id)
        .select_related('structure', 'structure__fee_head', 'fee_head')
        .order_by('structure_id', 'fee_head__order', 'fee_head_id')
    )
    paid_ids = set(
        FeeCollectionItem.objects.filter(admission=admission).values_list('structure_item_id', flat=True)
    )
    rows = []
    for it in items:
        if it.id in paid_ids or it.amount <= 0:
            continue
        head, top = it.fee_head, it.structure.fee_head
        name = head.name if head.id == top.id else f"{top.name} > {head.name}"
        rows.append((name, it.amount))
    return rows


def render_slip(admission, rows):
    total = sum((a for _, a in rows), Decimal('0'))
    paid = admission.payment_status == 'paid'
    lines = ''.join(
        f"<tr><td>{escape(n)}</td><td class='r'>{a:.2f}</td></tr>" for n, a in rows
    )
    if paid:
        pay_box = "<div class='ok'>পেমেন্ট সম্পন্ন হয়েছে।</div>"
    else:
        pay_box = (
            "<div class='pay'>"
            "<b>বিকাশ মার্চেন্ট পেমেন্ট করুন</b>"
            f"<div class='num'>{BKASH_MERCHANT_NUMBER}</div>"
            f"<div>রেফারেন্সে লিখুন: <b>{escape(admission.application_number or '')}</b></div>"
            "</div>"
        )
    return f"""<!DOCTYPE html>
<html lang="bn"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>আবেদন স্লিপ - {escape(admission.application_number or '')}</title>
<style>
body{{font-family:'Noto Sans Bengali','Kalpurush',Arial,sans-serif;margin:0;background:#f3f4f6;color:#111}}
.card{{max-width:560px;margin:16px auto;background:#fff;border:1px solid #ddd;border-radius:8px;padding:20px}}
h2{{margin:0 0 12px;text-align:center}}
table{{width:100%;border-collapse:collapse;margin:10px 0}}
td,th{{border:1px solid #ccc;padding:8px;text-align:left}}
.r{{text-align:right}}
.info td:first-child{{width:38%;background:#fafafa}}
.pay{{border:2px dashed #e2136e;border-radius:8px;padding:12px;text-align:center;margin-top:14px}}
.num{{font-size:28px;font-weight:bold;color:#e2136e;letter-spacing:1px;margin:6px 0}}
.ok{{border:2px solid #16a34a;color:#16a34a;border-radius:8px;padding:12px;text-align:center;margin-top:14px;font-weight:bold}}
button{{display:block;margin:14px auto 0;padding:10px 22px;font-size:16px;border:0;border-radius:6px;background:#2563eb;color:#fff}}
@media print{{body{{background:#fff}}.card{{border:0}}button{{display:none}}}}
</style></head><body><div class="card">
<h2>ভর্তি আবেদন স্লিপ</h2>
<table class="info">
<tr><td>Application ID</td><td><b>{escape(admission.application_number or '')}</b></td></tr>
<tr><td>শিক্ষার্থীর নাম</td><td>{escape(admission.student_name_english or '')}</td></tr>
<tr><td>শ্রেণি</td><td>{escape(str(admission.desired_class))}</td></tr>
</table>
<table><tr><th>ফি</th><th class="r">টাকা</th></tr>{lines}
<tr><td><b>মোট পরিশোধযোগ্য</b></td><td class="r"><b>{total:.2f}</b></td></tr></table>
{pay_box}
<button onclick="window.print()">ডাউনলোড / প্রিন্ট</button>
</div></body></html>"""



def _row(label, value):
    return f"<tr><td>{escape(label)}</td><td>{escape('' if value is None else str(value))}</td></tr>"


def render_copy(a, photo_url=None):
    yn = lambda v: 'হ্যাঁ' if v else 'না'
    photo = f'<img class="photo" src="{escape(photo_url)}">' if photo_url else ''
    present = ', '.join(filter(None, [a.present_address_village, a.present_address_post_office,
                                      a.present_address_sub_district, a.present_address_district]))
    permanent = ', '.join(filter(None, [a.permanent_address_village, a.permanent_address_post_office,
                                        a.permanent_address_sub_district, a.permanent_address_district]))
    student = ''.join([
        _row('Application ID', a.application_number),
        _row('ভর্তির শ্রেণি', a.desired_class),
        _row('নাম (ইংরেজি)', a.student_name_english),
        _row('নাম (বাংলা)', a.student_name_bangla),
        _row('জন্মনিবন্ধন নম্বর', a.birth_registration_number),
        _row('জন্ম তারিখ', a.date_of_birth),
        _row('লিঙ্গ', a.get_gender_display()),
        _row('ধর্ম', a.get_religion_display()),
        _row('আবেদনের তারিখ', a.admission_date),
    ])
    parents = ''.join([
        _row('পিতার নাম (ইংরেজি)', a.father_name_en),
        _row('পিতার নাম (বাংলা)', a.father_name_bn),
        _row('পিতার NID', a.father_nid_number),
        _row('মাতার নাম (ইংরেজি)', a.mother_name_en),
        _row('মাতার নাম (বাংলা)', a.mother_name_bn),
        _row('মাতার NID', a.mother_nid_number),
        _row('মোবাইল', a.mobile_number),
        _row('হোয়াটসঅ্যাপ আছে', yn(a.whatsapp_available)),
        _row('অভিভাবকের পেশা', a.guardian_profession),
        _row('পারিবারিক বার্ষিক আয়', a.family_annual_income),
        _row('বর্তমান ঠিকানা', present),
        _row('স্থায়ী ঠিকানা', permanent),
    ])
    return f"""<!DOCTYPE html>
<html lang="bn"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ভর্তি আবেদনের কপি - {escape(a.application_number or '')}</title>
<style>
body{{font-family:'Noto Sans Bengali','Kalpurush',Arial,sans-serif;margin:0;background:#f3f4f6;color:#111}}
.card{{max-width:760px;margin:16px auto;background:#fff;border:1px solid #ddd;border-radius:8px;padding:20px;position:relative}}
h2{{text-align:center;margin:0 0 12px}} h3{{margin:16px 0 6px}}
table{{width:100%;border-collapse:collapse}}
td{{border:1px solid #ccc;padding:7px;vertical-align:top}}
td:first-child{{width:36%;background:#fafafa}}
.photo{{position:absolute;right:20px;top:20px;width:90px;height:90px;object-fit:cover;border:1px solid #ccc}}
button{{display:block;margin:14px auto 0;padding:10px 22px;font-size:16px;border:0;border-radius:6px;background:#2563eb;color:#fff}}
@media print{{body{{background:#fff}}.card{{border:0}}button{{display:none}}}}
</style></head><body><div class="card">{photo}
<h2>ভর্তি আবেদনের কপি</h2>
<h3>শিক্ষার্থীর তথ্য</h3><table>{student}</table>
<h3>অভিভাবক ও যোগাযোগ</h3><table>{parents}</table>
<button onclick="window.print()">ডাউনলোড / প্রিন্ট</button>
</div></body></html>"""


class AdmissionFormViewSet(viewsets.ModelViewSet):
    """
    ViewSet for handling New Student Admission Form (Create) and Forms Management (List/Patch)

    List Query Parameters:
        admission_status (str): Filter by admission status (pending, interview, selected, rejected, enrolled)
        payment_status (str): Filter by payment status (pending, paid, failed)
        desired_class (str): Filter by desired class
        search (str): Search by student name, application number, or mobile number
    """
    queryset = StudentAdmission.objects.all().order_by('-admission_date') # Using default sorting or ordering
    serializer_class = StudentAdmissionSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    pagination_class = StandardPagination
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']
    # Query parameters filter fields
    filterset_fields = ['admission_status', 'desired_class', 'payment_status']
    search_fields = ['student_name_english', 'application_number', 'mobile_number']

    # <-- নতুন: নতুন আবেদন জমার একদম শুরুতে সময় দেখে। বন্ধ থাকলে এখানেই থামে, কিছু সেভ হয় না।
    def create(self, request, *args, **kwargs):
        AdmissionWindow.ensure_open()
        return super().create(request, *args, **kwargs)

    @swagger_auto_schema(
        manual_parameters=[
            openapi.Parameter(
                'admission_status',
                openapi.IN_QUERY,
                description="Filter by admission status",
                type=openapi.TYPE_STRING,
                enum=['pending', 'interview', 'selected', 'rejected', 'enrolled'],
                required=False,
            ),
            openapi.Parameter(
                'payment_status',
                openapi.IN_QUERY,
                description="Filter by payment status",
                type=openapi.TYPE_STRING,
                enum=['pending', 'paid', 'failed'],
                required=False,
            ),
            openapi.Parameter(
                'desired_class',
                openapi.IN_QUERY,
                description="Filter by desired class",
                type=openapi.TYPE_STRING,
                required=False,
            ),
            openapi.Parameter(
                'search',
                openapi.IN_QUERY,
                description="Search by student name (English), application number, or mobile number",
                type=openapi.TYPE_STRING,
                required=False,
            ),
        ],
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)
    
    def get_queryset(self):
        # Override to enable dynamic optimization (e.g. prefetch related data)
        return StudentAdmission.objects.prefetch_related('skills__skill', 'previous_academic_record').all()

    @swagger_auto_schema(
        request_body=ChangeStatusSerializer,
        responses={
            200: openapi.Response("Status updated", ChangeStatusSerializer),
            400: "Invalid status provided",
        },
    )
    @action(detail=True, methods=['patch'])
    def change_status(self, request, pk=None):
        """
        API for manually updating the application status to any valid value.
        """
        serializer = ChangeStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        admission = self.get_object()
        admission.admission_status = serializer.validated_data['status']
        admission.save()
        return Response({
            'message': f'Status updated to {admission.admission_status}',
            'status': admission.admission_status,
        })



def _download_response(html, name):
    """ফাইল হিসেবে ডাউনলোড করায়। সার্ভারে weasyprint থাকলে PDF, না থাকলে HTML ফাইল।"""
    try:
        from weasyprint import HTML
        resp = HttpResponse(HTML(string=html).write_pdf(), content_type='application/pdf')
        resp['Content-Disposition'] = f'attachment; filename="{name}.pdf"'
    except Exception:
        resp = HttpResponse(html, content_type='text/html; charset=utf-8')
        resp['Content-Disposition'] = f'attachment; filename="{name}.html"'
    return resp


class AdmissionSlipView(APIView):
    """আবেদন হলেই স্লিপ পাওয়া যাবে (পেমেন্টের আগেই)।"""
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, application_number):
        adm = (StudentAdmission.objects.select_related('desired_class')
               .filter(application_number=application_number).first())
        if not adm:
            return HttpResponse('এই Application ID পাওয়া যায়নি।', status=404,
                                content_type='text/plain; charset=utf-8')
        return _download_response(render_slip(adm, _fee_rows(adm)), f'slip-{application_number}')


class AdmissionCopyView(APIView):
    """admission_status = selected হলেই পুরো কপি পাওয়া যাবে।"""
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, application_number):
        a = (StudentAdmission.objects.select_related('desired_class')
             .filter(application_number=application_number).first())
        if not a:
            return HttpResponse('এই Application ID পাওয়া যায়নি।', status=404,
                                content_type='text/plain; charset=utf-8')
        if a.admission_status != 'selected':
            return HttpResponse('আপনার আবেদন এখনো Selected হয়নি, তাই কপি এখনো পাওয়া যাবে না।', status=403,
                                content_type='text/plain; charset=utf-8')
        photo = request.build_absolute_uri(a.profile_picture.url) if a.profile_picture else None
        return _download_response(render_copy(a, photo), f'copy-{application_number}')
