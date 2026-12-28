from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework import viewsets, filters, status
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.decorators import action
from rest_framework.response import Response
from apps.admissions.models import StudentAdmission
from apps.admissions.models.student_admission import AdmissionExamMarkss
from apps.admissions.serializers.form_serializers import (
    StudentAdmissionSerializer, ChangeStatusSerializer,
    BulkMarksSerializer, MarkPatchSerializer, ResultInputSerializer,
)
from django.db import transaction
from django.db.models import Q
from rest_framework import serializers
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


# ===== স্লিপ ও অ্যাডমিট কার্ড =====
SCHOOL_NAME = 'হরিখালী উচ্চ বিদ্যালয়'
from apps.admissions.views.admission_assets import LOGO_URL, SIGNATURE_URL   # লোগো ও স্বাক্ষর
# অ্যাডমিট কার্ডের নোট (সবার জন্য একই): ভর্তি পরীক্ষার নম্বর ও সময়। বদলাতে শুধু এই অংশ
ADMIT_TOTAL_MARKS = '১০০'
ADMIT_DURATION = '২ ঘণ্টা'
ADMIT_SUBJECTS = [('বাংলা', '৩০'), ('ইংরেজি', '৩০'), ('গণিত', '৪০')]

_CSS = """
*{-webkit-print-color-adjust:exact;print-color-adjust:exact}
body{font-family:'Noto Sans Bengali','Kalpurush',Arial,sans-serif;margin:0;background:#f3f4f6;color:#111}
.card{max-width:760px;margin:16px auto;background:#fff;border:1px solid #ddd;border-radius:8px;padding:20px;position:relative}
.hd{text-align:center;border-bottom:2px solid #111;padding-bottom:10px;margin-bottom:12px}
.hd img{height:70px;display:block;margin:0 auto 6px}
.hd .sn{font-size:22px;font-weight:bold}
.hd .tt{font-size:17px;margin-top:4px}
h3{margin:14px 0 6px}
table{width:100%;border-collapse:collapse}
td,th{border:1px solid #ccc;padding:7px;vertical-align:top;text-align:left}
td:first-child{width:36%;background:#fafafa}
.r{text-align:right}
.photo{position:absolute;right:20px;top:96px;width:90px;height:90px;object-fit:cover;border:1px solid #ccc}
.pay{border:2px dashed #e2136e;border-radius:8px;padding:12px;text-align:center;margin-top:14px}
.num{font-size:28px;font-weight:bold;color:#e2136e;letter-spacing:1px;margin:6px 0}
.step{margin:8px 0;font-size:15px}.small{font-size:12px;color:#475569}
.ok{border:2px solid #16a34a;color:#16a34a;border-radius:8px;padding:12px;text-align:center;margin-top:14px;font-weight:bold}
.note{margin-top:14px;padding:10px;border:1px dashed #999;border-radius:6px}
.sign{margin-top:30px;text-align:right}
.sign img{height:60px;display:block;margin-left:auto}
button{display:block;margin:14px auto 0;padding:10px 22px;font-size:16px;border:0;border-radius:6px;background:#2563eb;color:#fff}
@media print{body{background:#fff}.card{border:0}button{display:none}}
"""

_ADMIT_CSS = """
@page{size:A4;margin:0}
*{box-sizing:border-box;-webkit-print-color-adjust:exact;print-color-adjust:exact}
html,body{margin:0;padding:0}
body{font-family:'Noto Sans Bengali','Nirmala UI','Kalpurush',Arial,sans-serif;background:#eef1f6;color:#1f2937;line-height:1.3;font-size:13px}
.pg{width:210mm;height:296mm;margin:10px auto;padding:7mm;background:#fff;overflow:hidden;page-break-after:avoid;break-after:avoid}
.ac{height:100%;display:flex;flex-direction:column;border:3px double #1e3a8a;background:#fff;overflow:hidden}
.ac .body{flex:1}
.ac table{border-collapse:collapse;width:100%}
.ac .top{background:#1e3a8a;color:#fff;text-align:center;padding:14px 10px}
.ac .top img{height:70px;display:block;margin:0 auto 3px;background:#fff;border-radius:50%;padding:2px}
.ac .top .sn{font-size:25px;font-weight:bold}
.ac .top .sub{font-size:12px;opacity:.9}
.ac .title{text-align:center;margin:14px 0 4px}
.ac .title span{display:inline-block;border:2px solid #1e3a8a;color:#1e3a8a;font-weight:bold;font-size:15px;padding:3px 22px;border-radius:30px}
.ac .body{padding:10px 22px 4px}
.ac .idrow td{border:0;padding:0;vertical-align:top}
.ac .ph{width:120px;text-align:center}
.ac .ph img{width:108px;height:128px;object-fit:cover;border:2px solid #1e3a8a;display:block;margin:0 auto}
.ac .ph .appid{margin-top:4px;font-size:11px;color:#555}
.ac .ph .appid b{display:block;font-size:13px;color:#1e3a8a}
.ac .info td{border-bottom:1px solid #dfe3ea;padding:9px 6px;font-size:15px}
.ac .info td:first-child{width:28%;color:#475569;font-weight:600}
.ac h4{margin:22px 0 8px;font-size:14px;color:#fff;background:#1e3a8a;padding:3px 9px;border-radius:3px}
.ac .exam td{border:1px solid #cbd5e1;padding:10px 9px;font-size:15px}
.ac .exam td:first-child{background:#f1f5f9;width:26%;font-weight:600}
.ac .marks th{background:#e0e7ff;color:#1e3a8a;border:1px solid #cbd5e1;padding:11px 6px;font-size:15px}
.ac .marks td{border:1px solid #cbd5e1;padding:11px 6px;font-size:15px;text-align:center}
.ac .marks td.tt,.ac .marks th.tt{background:#f1f5f9;font-weight:bold}
.ac .note{margin-top:20px;padding:12px 14px;border:1px dashed #1e3a8a;border-radius:4px;background:#f8faff;font-size:14px}
.ac .sign{margin:6px 22px 18px;text-align:right;font-size:12px}
.ac .sign img{height:50px;display:block;margin-left:auto}
.ac .sign div{display:inline-block;border-top:1px solid #333;padding-top:2px;min-width:160px;text-align:center}
.ac button{display:block;margin:0 auto 10px;padding:8px 20px;font-size:15px;border:0;border-radius:6px;background:#1e3a8a;color:#fff}
@media print{html,body{background:#fff;width:210mm;height:296mm;overflow:hidden}.pg{margin:0}.ac button,.np{display:none}}
"""


def _row(label, value):
    return f"<tr><td>{escape(label)}</td><td>{escape('' if value is None else str(value))}</td></tr>"


def _page(title, inner):
    logo = f'<img src="{escape(LOGO_URL)}">' if LOGO_URL else ''
    return f"""<!DOCTYPE html>
<html lang="bn"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title><style>{_CSS}</style></head><body><div class="card">
<div class="hd">{logo}<div class="sn">{escape(SCHOOL_NAME)}</div><div class="tt">{escape(title)}</div></div>
{inner}
<button onclick="window.print()">ডাউনলোড / প্রিন্ট</button>
</div></body></html>"""


def _addr(*parts):
    return ', '.join(p for p in parts if p)


def _info_tables(a):
    yn = lambda v: 'হ্যাঁ' if v else 'না'
    student = ''.join([
        _row('Application ID', a.application_number),
        _row('ভর্তির শ্রেণি', a.desired_class),
        _row('শাখা', a.section.name if a.section_id else ''),
        _row('কোটা', a.get_quota_display()),
        _row('নাম (ইংরেজি)', a.student_name_english),
        _row('নাম (বাংলা)', a.student_name_bangla),
        _row('জন্মনিবন্ধন নম্বর', a.birth_registration_number),
        _row('জন্ম তারিখ', a.date_of_birth),
        _row('লিঙ্গ', a.get_gender_display()),
        _row('ধর্ম', a.get_religion_display()),
        _row('আবেদনের তারিখ', a.admission_date),
    ])
    parents = ''.join([
        _row('পিতার নাম', _addr(a.father_name_bn, a.father_name_en)),
        _row('পিতার NID', a.father_nid_number),
        _row('মাতার নাম', _addr(a.mother_name_bn, a.mother_name_en)),
        _row('মাতার NID', a.mother_nid_number),
        _row('মোবাইল', a.mobile_number),
        _row('হোয়াটসঅ্যাপ আছে', yn(a.whatsapp_available)),
        _row('অভিভাবকের পেশা', a.guardian_profession),
        _row('পারিবারিক বার্ষিক আয়', a.family_annual_income),
        _row('বর্তমান ঠিকানা', _addr(a.present_address_village, a.present_address_post_office,
                                      a.present_address_sub_district, a.present_address_district)),
        _row('স্থায়ী ঠিকানা', _addr(a.permanent_address_village, a.permanent_address_post_office,
                                      a.permanent_address_sub_district, a.permanent_address_district)),
    ])
    return student, parents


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
        rows.append((head.name if head.id == top.id else f"{top.name} > {head.name}", it.amount))
    return rows


def render_slip(a, rows, photo_url=None):
    """আবেদনের স্লিপ: সব তথ্য + পেমেন্টের তথ্য।"""
    student, parents = _info_tables(a)
    total = sum((x for _, x in rows), Decimal('0'))
    lines = ''.join(f"<tr><td>{escape(n)}</td><td class='r'>{x:.2f}</td></tr>" for n, x in rows)
    if a.payment_status == 'paid':
        pay = "<div class='ok'>পেমেন্ট সম্পন্ন হয়েছে।</div>"
    else:
        pay = ("<div class='pay'><b>আপনার ভর্তি আবেদনটি সম্পন্ন করতে বিকাশের মাধ্যমে ভর্তি ফি পরিশোধ করুন</b>"
               "<div class='step'>বিকাশ অ্যাপ → <b>Education Fee (এডুকেশন ফি)</b> → <b>হরিখালী উচ্চ বিদ্যালয়</b></div>"
               "<div>আপনার Application ID দিন:</div>"
               f"<div class='num'>{escape(a.application_number or '')}</div>"
               "<div class='small'>টাকার পরিমাণ মিলিয়ে নিয়ে পিন দিয়ে পেমেন্ট সম্পন্ন করুন।</div></div>")
    photo = f'<img class="photo" src="{escape(photo_url)}">' if photo_url else ''
    inner = (f"{photo}<h3>শিক্ষার্থীর তথ্য</h3><table>{student}</table>"
             f"<h3>অভিভাবক ও যোগাযোগ</h3><table>{parents}</table>"
             f"<h3>পেমেন্টের তথ্য</h3><table><tr><th>ফি</th><th class='r'>টাকা</th></tr>{lines}"
             f"<tr><td><b>মোট পরিশোধযোগ্য</b></td><td class='r'><b>{total:.2f}</b></td></tr></table>{pay}")
    # প্রিন্টে পুরো স্লিপ (পেমেন্টের নির্দেশসহ) এক পাতায় ধরাতে
    compact = ('<style>@page{size:A4;margin:8mm}@media print{body{background:#fff}'
               '.card{margin:0;border:0;padding:0;zoom:.8}th,td{padding:2px 8px!important;font-size:12px}'
               'h3{margin:8px 0 4px}.pay{margin-top:8px;padding:8px}.num{font-size:22px;margin:2px 0}'
               '.step{margin:3px 0}}</style>')
    return _page('ভর্তি আবেদন স্লিপ', compact + inner)


def render_admit(a, photo_url=None, exam=None):
    """অ্যাডমিট কার্ড: শিক্ষার্থীর তথ্য, পরীক্ষার তথ্য, নম্বর বণ্টন (নোট), প্রধান শিক্ষকের স্বাক্ষর।"""
    logo = f'<img src="{escape(LOGO_URL)}">' if LOGO_URL else ''
    photo = f'<img src="{escape(photo_url)}">' if photo_url else ''
    info = ''.join([
        _row('শিক্ষার্থীর নাম', _addr(a.student_name_bangla, a.student_name_english)),
        _row('পিতার নাম', _addr(a.father_name_bn, a.father_name_en)),
        _row('মাতার নাম', _addr(a.mother_name_bn, a.mother_name_en)),
        _row('ভর্তির শ্রেণি', a.desired_class),
        _row('শাখা', a.section.name if a.section_id else ''),
        _row('কোটা', a.get_quota_display()),
        _row('জন্ম তারিখ', a.date_of_birth),
        _row('মোবাইল', a.mobile_number),
    ])
    if exam:
        exam_rows = ''.join([
            _row('পরীক্ষার নাম', exam.exam_name),
            _row('পরীক্ষার তারিখ', exam.exam_date.strftime('%d-%m-%Y')),
            _row('সময়', exam.exam_time.strftime('%I:%M %p')),
            _row('কেন্দ্র / স্থান', exam.venue),
        ])
    else:
        exam_rows = _row('পরীক্ষা', 'পরীক্ষার সময়সূচি এখনো ঠিক হয়নি')
    heads = ''.join(f"<th>{escape(n)}</th>" for n, _ in ADMIT_SUBJECTS)
    vals = ''.join(f"<td>{escape(m)}</td>" for _, m in ADMIT_SUBJECTS)
    marks = (f"<table class='marks'><tr>{heads}<th class='tt'>মোট</th></tr>"
             f"<tr>{vals}<td class='tt'>{escape(ADMIT_TOTAL_MARKS)}</td></tr></table>")
    note = (f"<div class='note'><b>নোট:</b> ভর্তি পরীক্ষায় মোট {escape(ADMIT_TOTAL_MARKS)} নম্বর এবং "
            f"সময় {escape(ADMIT_DURATION)}।</div>")
    sig = f'<img src="{escape(SIGNATURE_URL)}">' if SIGNATURE_URL else ''
    return f"""<!DOCTYPE html>
<html lang="bn"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ভর্তি পরীক্ষার প্রবেশপত্র</title><style>{_ADMIT_CSS}</style></head><body><div class="pg"><div class="ac">
<div class="top">{logo}<div class="sn">{escape(SCHOOL_NAME)}</div><div class="sub">ভর্তি পরীক্ষা</div></div>
<div class="title"><span>প্রবেশপত্র (Admit Card)</span></div>
<div class="body">
<table class="idrow"><tr>
<td><table class="info">{info}</table></td>
<td class="ph">{photo}<div class="appid">Application ID<b>{escape(a.application_number or '')}</b></div></td>
</tr></table>
<h4>পরীক্ষার তথ্য</h4><table class="exam">{exam_rows}</table>
<h4>নম্বর বণ্টন</h4>{marks}
{note}
</div>
<div class="sign">{sig}<div>প্রধান শিক্ষকের স্বাক্ষর</div></div>
<button class="np" onclick="window.print()">ডাউনলোড / প্রিন্ট</button>
</div></div>
<script>
function fitOne(){{var b=document.querySelector('.ac .body');if(!b)return;b.style.zoom=1;var a=document.querySelector('.ac');var g=0;while(a.scrollHeight>a.clientHeight+1&&g++<30){{b.style.zoom=(parseFloat(b.style.zoom)*0.96).toFixed(3);}}}}
window.addEventListener('load',fitOne);window.addEventListener('beforeprint',fitOne);
</script></body></html>"""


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
    # ছবি (profile_picture) আপলোডের জন্য multipart লাগে
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    pagination_class = StandardPagination
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']
    # Query parameters filter fields
    filterset_fields = ['admission_status', 'desired_class', 'payment_status', 'section', 'quota']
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
        # ক্লাস ৬, ৭, ৮, ৯ ক্রমে; প্রতি ক্লাসে Application নম্বরের ক্রমে। শেষে id দেওয়া আছে যাতে পেজ ভাগ ঠিক থাকে।
        return (StudentAdmission.objects
                .select_related('desired_class', 'section')
                .prefetch_related('skills__skill')
                .order_by('desired_class__numeric_value', 'section__name', 'form_serial', 'id'))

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


def _html_to_pdf_bytes(html):
    """HTML থেকে PDF। আপনার প্রজেক্টে অ্যাডমিট কার্ড/মার্কশিটে যেটা চলে সেই Playwright (Chromium) আগে,
    না থাকলে weasyprint। দুটোই না থাকলে None।"""
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=[
                '--no-sandbox', '--disable-setuid-sandbox', '--disable-dev-shm-usage',
                '--disable-gpu', '--no-zygote', '--single-process'])
            try:
                page = browser.new_context().new_page()
                page.set_content(html, wait_until='load')
                return page.pdf(format='A4', print_background=True, prefer_css_page_size=True)
            finally:
                browser.close()
    except Exception:
        pass
    try:
        from weasyprint import HTML
        return HTML(string=html).write_pdf()
    except Exception:
        return None


def _download_response(html, name, request=None):
    """
    ডিফল্ট: আগের মতো HTML ফাইল (ফ্রন্টএন্ড এটা ব্লবে খুলে দেখায়, প্রিন্ট বোতাম সহ)।
    ?output=pdf দিলে আসল PDF ফাইল (Playwright বা weasyprint দিয়ে); বানাতে না পারলে HTML।
    """
    want_pdf = request is not None and (request.query_params.get('output') or '').lower() == 'pdf'
    pdf = _html_to_pdf_bytes(html) if want_pdf else None
    if pdf:
        resp = HttpResponse(pdf, content_type='application/pdf')
        resp['Content-Disposition'] = f'attachment; filename="{name}.pdf"'
    else:
        resp = HttpResponse(html, content_type='text/html; charset=utf-8')
        resp['Content-Disposition'] = f'attachment; filename="{name}.html"'
    resp['Access-Control-Expose-Headers'] = 'Content-Disposition'
    return resp


def _find(application_number):
    return (StudentAdmission.objects.select_related('desired_class', 'section')
            .filter(application_number=application_number).first())


def _text(msg, code):
    return HttpResponse(msg, status=code, content_type='text/plain; charset=utf-8')


def _next_exam():
    """সবচেয়ে কাছের (আজ বা পরের) scheduled পরীক্ষা। exam মডেল যেকোনো অ্যাপে থাকলেও নাম দিয়ে খুঁজে নেয়।"""
    from django.apps import apps
    from django.utils import timezone
    Exam = next((m for m in apps.get_models() if m.__name__ == 'student_admission_exam'), None)
    if not Exam:
        return None
    return (Exam.objects.filter(exam_status='scheduled', exam_date__gte=timezone.localdate())
            .order_by('exam_date', 'exam_time').first())


def _photo(request, a):
    """ছবি ফাইল থেকে সরাসরি পড়ে HTML এ বসানো হয় (PDF বানানোর সময় নেটওয়ার্ক লাগে না)। না পারলে URL।"""
    if not a.profile_picture:
        return None
    try:
        import base64, mimetypes
        with a.profile_picture.open('rb') as fh:
            data = fh.read()
        if len(data) <= 3 * 1024 * 1024:
            mime = mimetypes.guess_type(a.profile_picture.name)[0] or 'image/jpeg'
            return f"data:{mime};base64,{base64.b64encode(data).decode()}"
    except Exception:
        pass
    return request.build_absolute_uri(a.profile_picture.url)


class AdmissionSlipView(APIView):
    """আবেদন হলেই (pending থাকলেও) স্লিপ: সব তথ্য + পেমেন্টের তথ্য।"""
    authentication_classes = []
    permission_classes = [AllowAny]

    @swagger_auto_schema(manual_parameters=[
        openapi.Parameter('output', openapi.IN_QUERY, type=openapi.TYPE_STRING, required=False,
                          description="pdf দিলে PDF ফাইল; না দিলে HTML (ফ্রন্টএন্ড এটাই খোলে)")])
    def get(self, request, application_number):
        a = _find(application_number)
        if not a:
            return _text('এই Application ID পাওয়া যায়নি।', 404)
        return _download_response(render_slip(a, _fee_rows(a), _photo(request, a)), f'slip-{application_number}', request)


class AdmissionAdmitCardView(APIView):
    """admission_status = selected হলেই অ্যাডমিট কার্ড।"""
    authentication_classes = []
    permission_classes = [AllowAny]

    @swagger_auto_schema(manual_parameters=[
        openapi.Parameter('output', openapi.IN_QUERY, type=openapi.TYPE_STRING, required=False,
                          description="pdf দিলে PDF ফাইল; না দিলে HTML (ফ্রন্টএন্ড এটাই খোলে)")])
    def get(self, request, application_number):
        a = _find(application_number)
        if not a:
            return _text('এই Application ID পাওয়া যায়নি।', 404)
        if a.admission_status != 'selected':
            return _text('আপনার আবেদন এখনো Selected হয়নি, তাই অ্যাডমিট কার্ড এখনো পাওয়া যাবে না।', 403)
        return _download_response(render_admit(a, _photo(request, a), _next_exam()), f'admit-{application_number}', request)


class InternalStudentLookupView(APIView):
    """নবম শ্রেণির আবেদনে নিজ স্কুলের অষ্টম শ্রেণির (চালু) শিক্ষার্থীদের তালিকা।
    কোনো প্যারামিটার না দিলে সব অষ্টম শ্রেণির শিক্ষার্থীর নাম আসবে (যেকোনো সেকশনের)।
    ?search=<নাম বা Student ID> দিলে ছেঁকে দেখাবে। ফর্ম জমার সময় নির্বাচিত জনের `id` যাবে `internal_student` এ।"""
    authentication_classes = []
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        manual_parameters=[
            openapi.Parameter('search', openapi.IN_QUERY, type=openapi.TYPE_STRING, required=False,
                              description="নাম (অংশ) অথবা হুবহু Student ID — সংখ্যা দিলে শুধু আইডি মিলবে (ঐচ্ছিক)"),
            openapi.Parameter('academic_year', openapi.IN_QUERY, type=openapi.TYPE_STRING, required=False,
                              description="শিক্ষাবর্ষ (না দিলে চলতি সাল, যেমন 2027)"),
            openapi.Parameter('student_id', openapi.IN_QUERY, type=openapi.TYPE_STRING, required=False,
                              description="হুবহু Student ID (ঐচ্ছিক)"),
        ],
    )
    def get(self, request):
        from django.db.models import Q
        Student = StudentAdmission._meta.get_field('internal_student').related_model   # Student মডেল (শুধু পড়া হয়)
        qs = (Student.objects.select_related('class_name_static', 'section_static')
              .filter(status='active', class_name_static__numeric_value=8))
        # শিক্ষাবর্ষ = চলতি সাল (যেমন এখন ২০২৭ হলে শুধু ২০২৭ সালের অষ্টম শ্রেণির শিক্ষার্থী)
        from django.utils import timezone
        year = (request.query_params.get('academic_year') or '').strip() or str(timezone.localdate().year)
        qs = qs.filter(academic_year__startswith=year)
        # Student ID = Student তৈরি হওয়ার সময়ের স্বয়ংক্রিয় আইডি (pk), হুবহু মিলবে — ১৭ দিলে ১১৭/৩১৭ আসবে না
        sid = (request.query_params.get('student_id') or '').strip()
        q = (request.query_params.get('search') or '').strip()
        if sid:
            qs = qs.filter(pk=int(sid)) if sid.isdigit() else qs.none()
        if q:
            if q.isdigit():
                qs = qs.filter(pk=int(q))                      # সংখ্যা দিলে শুধু আইডি
            else:
                qs = qs.filter(Q(first_name__icontains=q) | Q(last_name__icontains=q) |
                               Q(full_name_bn__icontains=q))   # লেখা দিলে নাম
        qs = qs.order_by('first_name', 'last_name')[:500]
        applied = set(StudentAdmission.objects.filter(internal_student__isnull=False)
                      .values_list('internal_student_id', flat=True))
        data = [{
            'id': s.pk,
            'student_id': s.pk,
            'name_english': s.full_name,
            'name_bangla': s.full_name_bn,
            'admission_number': s.admission_number,
            'class_name': s.class_name_static.name if s.class_name_static_id else None,
            'section': s.section_static.name if s.section_static_id else None,
            'roll_number': s.roll_number,
            'already_applied': s.pk in applied,
        } for s in qs]
        return Response(data)


# ===== ভর্তি পরীক্ষার নম্বর এন্ট্রি ও ফলাফল =====
SECTION_CLASS_VALUE = 9          # শুধু নবম শ্রেণিতে শাখা আছে


def _class_is_nine(academic_class):
    return getattr(academic_class, 'numeric_value', None) == SECTION_CLASS_VALUE


def _candidates(class_id, section_id):
    """নম্বর এন্ট্রির যোগ্য: selected, অথবা যাদের নম্বর আগেই বসেছে (ফলাফলের পরে সংশোধনের জন্য)। enrolled বাদ।"""
    qs = (StudentAdmission.objects
          .select_related('desired_class', 'section', 'exam_mark')
          .filter(desired_class_id=class_id)
          .exclude(admission_status='enrolled')
          .filter(Q(admission_status='selected') | Q(exam_mark__isnull=False)))
    if section_id:
        qs = qs.filter(section_id=section_id)
    return qs


def _mark_of(a):
    try:
        return a.exam_mark
    except AdmissionExamMarkss.DoesNotExist:
        return None


def _ranked(admissions):
    """নম্বর বেশি আগে; সমান হলে গণিত, তারপর ইংরেজি, তারপর আগে আবেদন। অনুপস্থিত/নম্বরহীন শেষে।"""
    def key(a):
        m = _mark_of(a)
        absent = m is None or m.is_absent
        if absent:
            return (1, 0, 0, 0, a.form_serial or 10**9, a.id)
        return (0, -m.total, -m.math, -m.english, a.form_serial or 10**9, a.id)
    return sorted(admissions, key=key)


def _mark_row(a, rank=None):
    m = _mark_of(a)
    return {
        'rank': rank,
        'admission_id': a.id,
        'mark_id': m.id if m else None,
        'application_number': a.application_number,
        'name_english': a.student_name_english,
        'name_bangla': a.student_name_bangla,
        'class_name': str(a.desired_class),
        'section': a.section.name if a.section_id else None,
        'mobile_number': a.mobile_number,
        'admission_status': a.admission_status,
        'bangla': m.bangla if m else None,
        'english': m.english if m else None,
        'math': m.math if m else None,
        'total': m.total if m else None,
        'is_absent': m.is_absent if m else False,
    }


def _parse_scope(request, data=None):
    src = data if data is not None else request.query_params
    class_id = src.get('desired_class')
    section_id = src.get('section') or None
    if not class_id:
        raise serializers.ValidationError({'desired_class': 'ক্লাস দিন।'})
    from apps.admissions.models import StudentAdmission as _S
    cls = _S._meta.get_field('desired_class').related_model.objects.filter(pk=class_id).first()
    if not cls:
        raise serializers.ValidationError({'desired_class': 'ক্লাস পাওয়া যায়নি।'})
    if _class_is_nine(cls):
        if not section_id:
            raise serializers.ValidationError({'section': 'নবম শ্রেণির জন্য শাখা (section) দিন।'})
    else:
        section_id = None
    return cls, section_id


SCOPE_PARAMS = [
    openapi.Parameter('desired_class', openapi.IN_QUERY, description='ক্লাসের id', type=openapi.TYPE_INTEGER, required=True),
    openapi.Parameter('section', openapi.IN_QUERY, description='শাখার id (শুধু নবম শ্রেণিতে বাধ্যতামূলক)', type=openapi.TYPE_INTEGER, required=False),
]




class MarksListView(APIView):
    """নম্বর এন্ট্রির তালিকা: selected (এবং আগে নম্বর বসা) আবেদনকারী, ক্লাস/শাখা অনুযায়ী।"""

    @swagger_auto_schema(manual_parameters=SCOPE_PARAMS)
    def get(self, request):
        cls, section_id = _parse_scope(request)
        items = sorted(_candidates(cls.pk, section_id), key=lambda a: (a.form_serial or 10**9, a.id))
        return Response({'count': len(items), 'results': [_mark_row(a) for a in items]})


class MarksBulkView(APIView):
    """একসাথে অনেকের নম্বর সেভ (নতুন বা সংশোধন)। একটাও ভুল থাকলে কিছুই সেভ হয় না।"""

    @swagger_auto_schema(request_body=BulkMarksSerializer)
    def post(self, request):
        ser = BulkMarksSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        rows = ser.validated_data['marks']

        ids = [r['admission'] for r in rows if r.get('admission')]
        apps_ = [r['application_number'] for r in rows if r.get('application_number')]
        found = {}
        for a in StudentAdmission.objects.filter(Q(id__in=ids) | Q(application_number__in=apps_)).select_related('exam_mark'):
            found[a.id] = a
            found[a.application_number] = a

        errors, todo = [], []
        for i, r in enumerate(rows):
            a = found.get(r.get('admission')) or found.get(r.get('application_number'))
            if not a:
                errors.append({'row': i, 'error': 'আবেদন পাওয়া যায়নি।'}); continue
            if a.admission_status == 'enrolled':
                errors.append({'row': i, 'application_number': a.application_number, 'error': 'ভর্তি সম্পন্ন (enrolled), নম্বর বদলানো যাবে না।'}); continue
            if a.admission_status != 'selected' and _mark_of(a) is None:
                errors.append({'row': i, 'application_number': a.application_number,
                               'error': f'স্ট্যাটাস {a.admission_status}; শুধু selected এর নম্বর দেওয়া যায়।'}); continue
            todo.append((a, r))
        if errors:
            return Response({'saved': 0, 'errors': errors}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            for a, r in todo:
                m = _mark_of(a) or AdmissionExamMarkss(admission=a)
                m.is_absent = bool(r.get('is_absent'))
                if not m.is_absent:
                    m.bangla, m.english, m.math = r['bangla'], r['english'], r['math']
                m.save()
        return Response({'saved': len(todo), 'errors': []})


class MarkDetailView(APIView):
    """একজনের নম্বর দেখা ও সংশোধন (mark id দিয়ে)।"""

    def _get(self, pk):
        return AdmissionExamMarkss.objects.select_related('admission', 'admission__desired_class', 'admission__section').filter(pk=pk).first()

    def get(self, request, pk):
        m = self._get(pk)
        if not m:
            return Response({'detail': 'পাওয়া যায়নি।'}, status=404)
        return Response(_mark_row(m.admission))

    @swagger_auto_schema(request_body=MarkPatchSerializer)
    def patch(self, request, pk):
        m = self._get(pk)
        if not m:
            return Response({'detail': 'পাওয়া যায়নি।'}, status=404)
        if m.admission.admission_status == 'enrolled':
            return Response({'detail': 'ভর্তি সম্পন্ন (enrolled), নম্বর বদলানো যাবে না।'}, status=400)
        ser = MarkPatchSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        for f, v in ser.validated_data.items():
            setattr(m, f, v)
        m.save()
        return Response(_mark_row(StudentAdmission.objects.select_related('exam_mark', 'desired_class', 'section').get(pk=m.admission_id)))


class MeritListView(APIView):
    """মেধাতালিকা: নম্বর অনুযায়ী ক্রম।"""

    @swagger_auto_schema(manual_parameters=SCOPE_PARAMS)
    def get(self, request):
        cls, section_id = _parse_scope(request)
        ranked = _ranked(list(_candidates(cls.pk, section_id)))
        out, pos = [], 0
        for a in ranked:
            m = _mark_of(a)
            if m is not None and not m.is_absent:
                pos += 1
                out.append(_mark_row(a, rank=pos))
            else:
                out.append(_mark_row(a, rank=None))
        return Response({'count': len(out), 'results': out})


def _plan(cls, section_id, seats):
    ranked = _ranked(list(_candidates(cls.pk, section_id)))
    interview, rejected = [], []
    pos = 0
    for a in ranked:
        m = _mark_of(a)
        present = m is not None and not m.is_absent
        if present and pos < seats:
            pos += 1
            interview.append((a, pos))
        else:
            rejected.append(a)
    return ranked, interview, rejected


def _plan_summary(interview, rejected, seats):
    last = interview[-1][0] if interview else None
    nxt = next((a for a in rejected if _mark_of(a) and not _mark_of(a).is_absent), None)
    tie = bool(last and nxt and _mark_of(last).total == _mark_of(nxt).total)
    absent = sum(1 for a in rejected if _mark_of(a) is None or _mark_of(a).is_absent)
    return {
        'seats': seats,
        'interview_count': len(interview),
        'rejected_count': len(rejected),
        'absent_or_no_marks_count': absent,
        'cutoff_total': _mark_of(last).total if last else None,
        'tie_at_cutoff': tie,
        'tie_note': ('শেষ আসনে ও পরের জনের মোট নম্বর সমান; গণিত, ইংরেজি, তারপর আগে আবেদন দিয়ে ক্রম ঠিক হয়েছে।' if tie else ''),
    }


class _ResultBase(APIView):
    def _prepare(self, request):
        ser = ResultInputSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        cls, section_id = _parse_scope(request, {'desired_class': d['desired_class'], 'section': d.get('section')})
        return cls, section_id, d['seats']


class ResultPreviewView(_ResultBase):
    """প্রিভিউ: কতজন interview, কতজন rejected হবে। কিছুই বদলায় না।"""

    @swagger_auto_schema(request_body=ResultInputSerializer)
    def post(self, request):
        cls, section_id, seats = self._prepare(request)
        _, interview, rejected = _plan(cls, section_id, seats)
        data = _plan_summary(interview, rejected, seats)
        data['interview'] = [_mark_row(a, rank=r) for a, r in interview]
        data['rejected'] = [_mark_row(a) for a in rejected]
        return Response(data)


class ResultPublishView(_ResultBase):
    """ফলাফল প্রস্তুত: সেরা N জন -> interview, বাকিরা (অনুপস্থিত/নম্বরহীন সহ) -> rejected।"""

    @swagger_auto_schema(request_body=ResultInputSerializer)
    def post(self, request):
        cls, section_id, seats = self._prepare(request)
        with transaction.atomic():
            _, interview, rejected = _plan(cls, section_id, seats)
            for a, _r in interview:
                if a.admission_status != 'interview':
                    a.admission_status = 'interview'
                    a.save(update_fields=['admission_status'])
            for a in rejected:
                if _mark_of(a) is None:                       # নম্বর না দেওয়া = অনুপস্থিত; পরে সংশোধন করা যাবে
                    AdmissionExamMarkss.objects.create(admission=a, is_absent=True)
                if a.admission_status != 'rejected':
                    a.admission_status = 'rejected'
                    a.save(update_fields=['admission_status'])
        data = _plan_summary(interview, rejected, seats)
        data['message'] = 'ফলাফল প্রস্তুত হয়েছে।'
        return Response(data)


# ===== ভর্তি পরীক্ষার সিট স্লিপ (A4 এ ৮টা, সব ক্লাস একসাথে এক PDF) =====
SEAT_SLIPS_PER_PAGE = 8                  # ২ কলাম x ৪ সারি
SEAT_SLIP_NEW_PAGE_PER_CLASS = True      # True: প্রতি ক্লাস নতুন পাতা থেকে শুরু; False: একটানা

_SEAT_CSS = """
@page{size:A4;margin:0}
*{box-sizing:border-box;-webkit-print-color-adjust:exact;print-color-adjust:exact}
html,body{margin:0;padding:0}
body{font-family:'Noto Sans Bengali','Nirmala UI','Kalpurush',Arial,sans-serif;background:#eef1f6;color:#1f2937}
.pg{width:210mm;height:296mm;margin:0 auto;display:grid;grid-template-columns:1fr 1fr;grid-template-rows:repeat(4,1fr);background:#fff;page-break-after:always;break-after:page;overflow:hidden}
.pg:last-child{page-break-after:auto;break-after:auto}
.cell{border:0.3mm dashed #8a8f98;padding:2.2mm;display:flex}
.sl{flex:1;display:flex;flex-direction:column;border:0.5mm solid #1e3a8a;border-radius:2mm;overflow:hidden}
.sl .h{background:#1e3a8a;color:#fff;display:flex;align-items:center;gap:2.5mm;padding:1.6mm 2.5mm}
.sl .h img{height:11mm;width:11mm;object-fit:contain;background:#fff;border-radius:50%;padding:0.4mm}
.sl .h .sn{font-size:15px;font-weight:bold;line-height:1.15}
.sl .h .ex{font-size:11px;opacity:.92;line-height:1.2}
.sl .b{flex:1;display:flex;align-items:center;gap:3mm;padding:2mm 2.8mm}
.sl .ph{width:27mm;height:33.5mm;border:0.4mm solid #1e3a8a;border-radius:1mm;object-fit:cover;flex:none;background:#f1f5f9}
.sl .ph.no{display:flex;align-items:center;justify-content:center;font-size:9px;color:#94a3b8;text-align:center}
.sl .inf{flex:1;min-width:0}
.sl .nb{font-size:17px;font-weight:bold;line-height:1.25;color:#111827;word-break:break-word}
.sl .ne{font-size:11.5px;color:#475569;margin-top:0.8mm;letter-spacing:.2px;word-break:break-word}
.sl .idl{font-size:9.5px;color:#64748b;margin-top:2.2mm;line-height:1}
.sl .id{font-size:16.5px;font-weight:bold;color:#1e3a8a;letter-spacing:.4px;line-height:1.25}
.sl .f{background:#e0e7ff;color:#1e3a8a;text-align:center;font-weight:bold;font-size:15px;padding:1.1mm 2mm}
@media screen{.pg{margin:8px auto;box-shadow:0 0 6px rgba(0,0,0,.2)}}
@media print{html,body{background:#fff}}
"""


def _seat_photo(a):
    """ছবি ছোট করে (PDF হালকা রাখতে) data-uri। ছবি না থাকলে None।"""
    if not a.profile_picture:
        return None
    try:
        import base64
        from io import BytesIO
        from PIL import Image
        with a.profile_picture.open('rb') as fh:
            img = Image.open(fh)
            img.load()
        img = img.convert('RGB')
        img.thumbnail((240, 300))
        buf = BytesIO()
        img.save(buf, 'JPEG', quality=82)
        return 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        return None


def _seat_class_label(a):
    label = getattr(a.desired_class, 'name', None) or str(a.desired_class)
    if a.section_id:
        label += f' — {a.section.name}'
    return label


def _seat_slip_html(a, exam_title):
    logo = f'<img src="{escape(LOGO_URL)}">' if LOGO_URL else ''
    photo = _seat_photo(a)
    ph = (f'<img class="ph" src="{photo}">' if photo
          else '<div class="ph no">ছবি<br>নেই</div>')
    name_bn = a.student_name_bangla or a.student_name_english or ''
    return f"""<div class="cell"><div class="sl">
<div class="h">{logo}<div><div class="sn">{escape(SCHOOL_NAME)}</div><div class="ex">{escape(exam_title)}</div></div></div>
<div class="b">{ph}<div class="inf">
<div class="nb">{escape(name_bn)}</div>
<div class="ne">{escape((a.student_name_english or '').upper())}</div>
<div class="idl">Application ID</div><div class="id">{escape(a.application_number or '')}</div>
</div></div>
<div class="f">শ্রেণি: {escape(_seat_class_label(a))}</div>
</div></div>"""


def _seat_slips_document(admissions, exam_title):
    pages, cur, cur_class = [], [], None
    for a in admissions:
        if SEAT_SLIP_NEW_PAGE_PER_CLASS and cur and a.desired_class_id != cur_class:
            pages.append(cur)
            cur = []
        cur_class = a.desired_class_id
        cur.append(_seat_slip_html(a, exam_title))
        if len(cur) == SEAT_SLIPS_PER_PAGE:
            pages.append(cur)
            cur = []
    if cur:
        pages.append(cur)
    body = ''.join(f'<div class="pg">{"".join(p)}</div>' for p in pages)
    return (f'<!DOCTYPE html><html lang="bn"><head><meta charset="utf-8">'
            f'<title>সিট স্লিপ</title><style>{_SEAT_CSS}</style></head><body>{body}</body></html>')


class SeatSlipsView(APIView):
    """
    ভর্তি পরীক্ষার সিট স্লিপ: A4 এ ৮টা, ক্লাস অনুযায়ী (৬, ৭, ৮, ৯ ...) সব একটা PDF এ।
    ফিল্টার (সব ঐচ্ছিক): desired_class (id), section (id), status (ডিফল্ট selected; সব আবেদনকারী চাইলে all)।
    ডিফল্ট আউটপুট PDF ফাইল। ?output=html দিলে ব্রাউজারে দেখার HTML।
    """

    @swagger_auto_schema(manual_parameters=[
        openapi.Parameter('desired_class', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, required=False,
                          description='শুধু এই ক্লাস। না দিলে সব ক্লাস'),
        openapi.Parameter('section', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, required=False,
                          description='শুধু এই শাখা (নবম শ্রেণি)'),
        openapi.Parameter('status', openapi.IN_QUERY, type=openapi.TYPE_STRING, required=False,
                          description='ডিফল্ট selected। pending/interview/rejected/enrolled অথবা all'),
        openapi.Parameter('output', openapi.IN_QUERY, type=openapi.TYPE_STRING, required=False,
                          description='html দিলে HTML; না দিলে PDF'),
    ])
    def get(self, request):
        qs = (StudentAdmission.objects.select_related('desired_class', 'section')
              .order_by('desired_class__numeric_value', 'section__name', 'form_serial', 'id'))
        st = (request.query_params.get('status') or 'selected').lower()
        if st != 'all':
            qs = qs.filter(admission_status=st)
        cls = request.query_params.get('desired_class')
        if cls:
            qs = qs.filter(desired_class_id=cls)
        sec = request.query_params.get('section')
        if sec:
            qs = qs.filter(section_id=sec)
        admissions = list(qs)
        if not admissions:
            return _text('স্লিপ বানানোর মতো কোনো আবেদনকারী পাওয়া যায়নি।', 404)

        exam = _next_exam()
        exam_title = getattr(exam, 'exam_name', None) or 'ভর্তি পরীক্ষা'
        html = _seat_slips_document(admissions, exam_title)

        if (request.query_params.get('output') or '').lower() == 'html':
            return HttpResponse(html, content_type='text/html; charset=utf-8')
        pdf = _html_to_pdf_bytes(html)
        if not pdf:
            return _text('PDF বানানো যায়নি (Playwright/weasyprint চালু নেই)। ?output=html দিয়ে দেখুন।', 500)
        resp = HttpResponse(pdf, content_type='application/pdf')
        resp['Content-Disposition'] = 'attachment; filename="seat-slips.pdf"'
        resp['Access-Control-Expose-Headers'] = 'Content-Disposition'
        
        return resp
