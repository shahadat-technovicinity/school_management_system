"""
ছাত্রছাত্রীদের গলায় ঝোলানোর ID card (54mm x 86mm, এক পিঠ) — PDF download।
  - student_id দিলে: শুধু ওই একজনের কার্ড, কার্ডের মাপের এক পাতা
  - class_id (ও section_id) দিলে: A4 পাতায় ৯টা করে কার্ড
  - কিছু না দিলে: ক্লাস/সেকশন বাছাই করার ছোট page
"""
import base64
import io
import json
from html import escape as e

from django.http import HttpResponse
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from PIL import Image, ImageOps
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from apps.admissions.models import StudentAdmission
from apps.students.models import Student
from exam_mm_exmroutine_exmadmit.views import SCHOOL_LOGO_B64
from exam_mm_result_archive.views import _roll_key, html_to_pdf, load_font_base64

SCHOOL_NAME = 'হরিখালী উচ্চ বিদ্যালয়'
SCHOOL_DETAILS = ('গ্রাম: হাঁসরাজ, ডাকঘর: হরিখালী, থানা: সোনাতলা, জেলা: বগুড়া<br>'
                  'EIIN: 119917 &nbsp;|&nbsp; www.harikhalihs.edu.bd')
PER_PAGE = 9


def _photo_file(student):
    """ছাত্রের প্রোফাইলের ছবি; না থাকলে ভর্তির আবেদনে দেওয়া ছবি (admission_number = ADM-<id>)।"""
    if student.photo:
        return student.photo
    prefix, _, number = (student.admission_number or '').partition('-')
    if prefix == 'ADM' and number.isdigit():
        admission = StudentAdmission.objects.filter(id=number).only('profile_picture').first()
        if admission and admission.profile_picture:
            return admission.profile_picture
    return None


def _photo_html(student):
    field = _photo_file(student)
    if field:
        try:
            with field.open('rb') as handle:
                image = ImageOps.exif_transpose(Image.open(handle)).convert('RGB')
            image = ImageOps.fit(image, (300, 360), centering=(0.5, 0.35))
            buffer = io.BytesIO()
            image.save(buffer, 'JPEG', quality=85)
            data = base64.b64encode(buffer.getvalue()).decode()
            return f"<img class='photo' src='data:image/jpeg;base64,{data}' alt=''>"
        except (OSError, ValueError):
            pass  # ফাইল হারিয়ে গেলে বা নষ্ট হলে খালি ঘর
    return "<div class='photo empty'>ছবি</div>"


def _background(uid):
    """কার্ডের ওপর-নিচের নীল ঢেউ (মাপ mm এ)।"""
    return (
        "<svg class='bg' viewBox='0 0 54 86' preserveAspectRatio='none'>"
        f"<defs><linearGradient id='g{uid}' x1='0' y1='0' x2='1' y2='1'>"
        "<stop offset='0' stop-color='#172c6e'/><stop offset='.55' stop-color='#1e3a8a'/>"
        "<stop offset='1' stop-color='#2563eb'/></linearGradient></defs>"
        "<path d='M0 0H54V27C40 35 22 22 0 32Z' fill='#93b4f5'/>"
        f"<path d='M0 0H54V25C39 33 21 20 0 30Z' fill='url(#g{uid})'/>"
        "<circle cx='50' cy='3' r='11' fill='#fff' opacity='.07'/>"
        "<circle cx='2' cy='22' r='8' fill='#fff' opacity='.06'/>"
        "<path d='M0 74C18 67 34 80 54 72V86H0Z' fill='#93b4f5'/>"
        f"<path d='M0 76C18 69 34 82 54 74V86H0Z' fill='url(#g{uid})'/>"
        "</svg>"
    )


def _card(student):
    logo = f"<img src='data:image/png;base64,{SCHOOL_LOGO_B64}' alt=''>" if SCHOOL_LOGO_B64 else ''
    name = e(student.full_name)
    long_name = ' long' if len(student.full_name) > 20 else ''
    return (
        "<div class='card'>"
        f"{_background(student.id)}"
        f"<div class='logo'>{logo}</div>"
        f"<div class='sname'>{e(SCHOOL_NAME)}</div>"
        f"{_photo_html(student)}"
        f"<div class='name{long_name}'><span>{name}</span></div>"
        f"<div class='sid'>ID : {student.id}</div>"
        "<div class='call'><div class='label'>জরুরি ফোন</div>"
        f"<div class='phone'>{e(student.primary_contact_number or '-')}</div></div>"
        f"<div class='addr'>{SCHOOL_DETAILS}</div>"
        "</div>"
    )


def render_cards(students, single=False):
    cards = [_card(s) for s in students]
    if single:
        pages = cards
        page_css = '@page{size:54mm 86mm;margin:0}.page{width:54mm;height:86mm}'
    else:
        pages = [''.join(cards[i:i + PER_PAGE]) for i in range(0, len(cards), PER_PAGE)]
        page_css = ('@page{size:A4 portrait;margin:0}.page{width:210mm;height:296mm;display:grid;'
                    'grid-template-columns:repeat(3,54mm);grid-auto-rows:86mm;gap:6mm;'
                    'justify-content:center;align-content:center}')
    page_class = 'page one' if single else 'page'
    body = ''.join(f"<div class='{page_class}'>{page}</div>" for page in pages)
    font = load_font_base64()
    font_css = ("@font-face{font-family:'SolaimanLipi';src:url(data:font/ttf;base64,%s) format('truetype');}" % font
                if font else '')
    return f"""<!doctype html><html><head><meta charset='utf-8'><title>Student ID Card</title><style>{font_css}
{page_css}
*{{box-sizing:border-box;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
body{{margin:0;font-family:'SolaimanLipi',Arial,sans-serif;color:#14231a;text-align:center}}
.page{{overflow:hidden;page-break-after:always}} .page:last-child{{page-break-after:auto}}
.card{{position:relative;width:54mm;height:86mm;overflow:hidden;background:#fff}}
.card>*{{position:absolute}}
.page:not(.one) .card{{outline:.2mm dashed #94a3b8}}
.bg{{left:0;top:0;width:54mm;height:86mm}}
.logo{{left:22.5mm;top:1.8mm;width:9mm;height:9mm;border-radius:50%;background:#fff;
box-shadow:0 0 0 .5mm #93b4f5}}
.logo img{{width:100%;height:100%;object-fit:contain;padding:.7mm}}
.sname{{left:0;right:0;top:11.6mm;font-size:13px;font-weight:bold;color:#fff;line-height:5mm;
text-shadow:0 1px 2px rgba(0,0,0,.35)}}
.photo{{left:14.5mm;top:18.5mm;width:25mm;height:30mm;border:.9mm solid #fff;border-radius:4mm;
box-shadow:0 0 0 .6mm #1e3a8a,0 1.2mm 2.5mm rgba(30,58,138,.35)}}
.empty{{line-height:28mm;color:#94a3b8;font-size:12px;background:#eef2ff}}
.name{{left:2mm;right:2mm;top:50mm;height:8mm;display:flex;align-items:center;justify-content:center;
font-size:12.5px;font-weight:bold;line-height:1.1;color:#1e3a8a;overflow:hidden;text-transform:uppercase}}
.name.long{{font-size:10px}}
.sid{{left:13mm;right:13mm;top:59mm;height:5.2mm;line-height:5.2mm;border-radius:3mm;color:#fff;
font-size:11px;font-weight:bold;letter-spacing:.5px;background:linear-gradient(90deg,#1e3a8a,#2563eb)}}
.call{{left:8mm;right:8mm;top:65.4mm;line-height:1.1;border-top:.3mm solid #c7d2fe;padding-top:.6mm}}
.label{{font-size:7.5px;color:#64748b}}
.phone{{font-size:12.5px;font-weight:bold;color:#111827;letter-spacing:.6px}}
.addr{{left:1mm;right:1mm;bottom:1.3mm;font-size:6.8px;line-height:1.35;color:#fff}}
</style></head><body>{body}</body></html>"""


def search_page():
    rows = (Student.objects.filter(status='active', class_name_static__isnull=False)
            .values_list('class_name_static_id', 'class_name_static__name',
                         'section_static_id', 'section_static__name')
            .order_by('class_name_static__numeric_value', 'section_static__name').distinct())
    classes = {}
    for class_id, class_name, section_id, section_name in rows:
        item = classes.setdefault(class_id, {'name': class_name, 'sections': []})
        if section_id:
            item['sections'].append([section_id, section_name])
    options = ''.join(f"<option value='{i}'>{e(c['name'])}</option>" for i, c in classes.items())
    data = json.dumps({str(i): c['sections'] for i, c in classes.items()}).replace('<', '\\u003c')
    return f"""<!doctype html><html><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width,initial-scale=1'><title>Student ID Card</title>
<style>body{{font-family:sans-serif;max-width:360px;margin:30px auto;padding:0 12px}}
select,input,button{{width:100%;padding:8px;margin:4px 0 12px;box-sizing:border-box;font-size:15px}}
button{{background:#0b5d34;color:#fff;border:0;border-radius:4px}}</style></head><body>
<h2>স্টুডেন্ট ID কার্ড</h2>
<form method='get'>শ্রেণি<select name='class_id' id='c' required>{options}</select>
শাখা<select name='section_id' id='s'></select><button>PDF ডাউনলোড</button></form>
<form method='get'>অথবা একজনের Student ID<input name='student_id' type='number' required>
<button>PDF ডাউনলোড</button></form>
<script>const d={data},c=document.getElementById('c'),s=document.getElementById('s');
function f(){{s.length=0;s.add(new Option('সব শাখা',''));(d[c.value]||[]).forEach(x=>s.add(new Option(x[1],x[0])))}}
s.onchange=()=>s.name=s.value?'section_id':'';c.onchange=f;f();</script></body></html>"""


class StudentIdCardView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_summary='Student ID card (PDF)',
        manual_parameters=[
            openapi.Parameter('class_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, required=False),
            openapi.Parameter('section_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, required=False),
            openapi.Parameter('student_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, required=False),
        ],
    )
    def get(self, request):
        values = {key: request.query_params.get(key) or None
                  for key in ('class_id', 'section_id', 'student_id')}
        if any(v and not v.isdigit() for v in values.values()):
            return HttpResponse('class_id, section_id, student_id অবশ্যই সংখ্যা হবে।', status=400,
                                content_type='text/plain; charset=utf-8')
        if not values['class_id'] and not values['student_id']:
            return HttpResponse(search_page())

        if values['student_id']:
            students = list(Student.objects.filter(id=values['student_id']))
        else:
            query = Student.objects.filter(status='active', class_name_static_id=values['class_id'])
            if values['section_id']:
                query = query.filter(section_static_id=values['section_id'])
            students = sorted(query, key=lambda s: (s.section_static_id or 0, _roll_key(s.roll_number), s.id))
        if not students:
            return HttpResponse('কোনো ছাত্র পাওয়া যায়নি।', status=404, content_type='text/plain; charset=utf-8')

        # প্রতিটা কার্ডের মাপ CSS এর @page থেকেই আসে
        pdf = html_to_pdf(render_cards(students, single=bool(values['student_id'])), landscape=False)
        name = (f"ID_{values['student_id']}" if values['student_id']
                else f"ID_class{values['class_id']}" + (f"_section{values['section_id']}" if values['section_id'] else ''))
        response = HttpResponse(pdf, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="{name}.pdf"'
        return response
