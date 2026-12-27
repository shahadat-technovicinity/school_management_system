"""
প্রত্যয়ন পত্র (Attestation Certificate) — Student ID দিলে PDF download।
তথ্য আসে Student ও GuardianDetails থেকে; যেটা ডেটাবেসে নেই সেখানে হাতে লেখার ফাঁকা ঘর থাকে।
"""
from html import escape as e

from django.http import HttpResponse
from django.utils import timezone
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from apps.students.models import Student
from exam_mm_exmroutine_exmadmit.views import SCHOOL_LOGO_B64
from exam_mm_result_archive.views import html_to_pdf, load_font_base64

SCHOOL_NAME = 'হরিখালী উচ্চ বিদ্যালয়'
BLANK = "<span class='blank'></span>"
BN_DIGITS = str.maketrans('0123456789', '০১২৩৪৫৬৭৮৯')
MONTHS = ('জানুয়ারি', 'ফেব্রুয়ারি', 'মার্চ', 'এপ্রিল', 'মে', 'জুন',
          'জুলাই', 'আগস্ট', 'সেপ্টেম্বর', 'অক্টোবর', 'নভেম্বর', 'ডিসেম্বর')
# ০ থেকে ৯৯ পর্যন্ত কথায়
WORDS = (
    'শূন্য এক দুই তিন চার পাঁচ ছয় সাত আট নয় '
    'দশ এগারো বারো তেরো চৌদ্দ পনেরো ষোল সতেরো আঠারো উনিশ '
    'বিশ একুশ বাইশ তেইশ চব্বিশ পঁচিশ ছাব্বিশ সাতাশ আটাশ উনত্রিশ '
    'ত্রিশ একত্রিশ বত্রিশ তেত্রিশ চৌত্রিশ পঁয়ত্রিশ ছত্রিশ সাঁইত্রিশ আটত্রিশ উনচল্লিশ '
    'চল্লিশ একচল্লিশ বিয়াল্লিশ তেতাল্লিশ চুয়াল্লিশ পঁয়তাল্লিশ ছেচল্লিশ সাতচল্লিশ আটচল্লিশ উনপঞ্চাশ '
    'পঞ্চাশ একান্ন বায়ান্ন তিপ্পান্ন চুয়ান্ন পঞ্চান্ন ছাপ্পান্ন সাতান্ন আটান্ন উনষাট '
    'ষাট একষট্টি বাষট্টি তেষট্টি চৌষট্টি পঁয়ষট্টি ছেষট্টি সাতষট্টি আটষট্টি উনসত্তর '
    'সত্তর একাত্তর বাহাত্তর তিয়াত্তর চুয়াত্তর পঁচাত্তর ছিয়াত্তর সাতাত্তর আটাত্তর উনআশি '
    'আশি একাশি বিরাশি তিরাশি চুরাশি পঁচাশি ছিয়াশি সাতাশি অষ্টাশি উননব্বই '
    'নব্বই একানব্বই বিরানব্বই তিরানব্বই চুরানব্বই পঁচানব্বই ছিয়ানব্বই সাতানব্বই আটানব্বই নিরানব্বই'
).split()


def bn(value):
    return str(value).translate(BN_DIGITS)


def year_in_words(year):
    """১৯৮৪ → উনিশ শত চুরাশি, ২০১২ → দুই হাজার বারো"""
    if year < 2000:
        head = f'{WORDS[year // 100]} শত'
    else:
        head = f'{WORDS[year // 1000]} হাজার'
        if year % 1000 // 100:
            head += f' {WORDS[year % 1000 // 100]} শত'
    return f'{head} {WORDS[year % 100]}' if year % 100 else head


def date_in_words(day):
    return f'{WORDS[day.day]} {MONTHS[day.month - 1]} {year_in_words(day.year)}'


def _clean(*values):
    """প্রথম যে মানটা আসল তথ্য ('.', 'TBA' ইত্যাদি বাদ)।"""
    for value in values:
        text = str(value or '').strip()
        if text.strip('.-_ ') and text.upper() not in ('TBA', 'N/A'):
            return text
    return ''


def _value(text):
    return f"<b>{e(text)}</b>" if text else BLANK


def render_certificate(student):
    guardian = getattr(student, 'guardian_info', None)

    def address(field):
        return _value(_clean(getattr(guardian, f'permanent_address_{field}', ''),
                             getattr(guardian, f'present_address_{field}', '')))

    # ভর্তি থেকে আসা ছাত্রদের বাংলা নাম last_name এ জমা আছে
    last = student.last_name or ''
    last_bn = last if any('\u0980' <= ch <= '\u09ff' for ch in last) else ''
    name = _clean(student.full_name_bn, last_bn, student.full_name)
    father = _clean(getattr(guardian, 'father_name_bn', ''), getattr(guardian, 'father_name', ''))
    class_name = _clean(getattr(student.class_name_static, 'name', ''))
    section = _clean(getattr(student.section_static, 'name', ''))
    year = _clean(student.academic_year)
    today = timezone.localdate()

    # আজকের কাছাকাছি সালের জন্ম তারিখ ভুল এন্ট্রি, সনদে ছাপা হবে না
    born = student.date_of_birth
    if born and 1900 < born.year <= today.year - 5:
        birth = f"<b>{bn(born.strftime('%d.%m.%Y'))} ({date_in_words(born)})</b>"
    else:
        birth = BLANK

    studying = student.status == 'active' and year[:4].isdigit() and int(year[:4]) >= today.year
    # এক কোণার নকশা, বাকি তিনটা এটাকেই উল্টে বসানো
    ornament = (
        "<svg class='corner' viewBox='0 0 20 20' style='{}' fill='none' stroke='#1e3a8a'>"
        "<path d='M1 19V4Q1 1 4 1H19' stroke-width='.7'/>"
        "<path d='M3.6 14V7Q7 7 7 3.6H14' stroke-width='.35' stroke='#2563eb'/>"
        "<circle cx='7' cy='7' r='1.1' fill='#1e3a8a' stroke='none'/></svg>"
    )
    corners = ''.join(ornament.format(style) for style in (
        'left:11.6mm;top:11.6mm', 'right:11.6mm;top:11.6mm;transform:scaleX(-1)',
        'left:11.6mm;bottom:11.6mm;transform:scaleY(-1)', 'right:11.6mm;bottom:11.6mm;transform:scale(-1)'))
    logo = f"<img src='data:image/png;base64,{SCHOOL_LOGO_B64}' alt=''>" if SCHOOL_LOGO_B64 else ''
    mark = f"<img class='mark' src='data:image/png;base64,{SCHOOL_LOGO_B64}' alt=''>" if SCHOOL_LOGO_B64 else ''
    font = load_font_base64()
    font_css = ("@font-face{font-family:'SolaimanLipi';src:url(data:font/ttf;base64,%s) format('truetype');}" % font
                if font else '')
    return f"""<!doctype html><html><head><meta charset='utf-8'><title>প্রত্যয়ন পত্র</title><style>{font_css}
@page{{size:A4 landscape;margin:0}}
*{{box-sizing:border-box;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
body{{margin:0;font-family:'SolaimanLipi',Arial,sans-serif;color:#111827}}
.page{{position:relative;width:297mm;height:209mm;overflow:hidden;background:#fff}}
.outer{{position:absolute;inset:8mm;border:1.2mm solid #1e3a8a}}
.inner{{position:absolute;inset:10.6mm;border:.35mm solid #93b4f5}}
.corner{{position:absolute;width:20mm;height:20mm}}
.mark{{position:absolute;left:98mm;top:58mm;width:101mm;opacity:.06}}
.content{{position:absolute;left:24mm;right:24mm;top:19mm;bottom:19mm}}
header{{position:relative;text-align:center;border-bottom:.8mm double #1e3a8a;padding-bottom:4mm}}
header img{{position:absolute;left:2mm;top:0;height:27mm}}
h1{{margin:0;font-size:38px;line-height:1.2;color:#1e3a8a}}
header div{{font-size:15px;line-height:1.5;color:#374151}}
.title{{display:flex;align-items:center;justify-content:center;gap:5mm;margin:9mm 0 8mm}}
.title i{{width:34mm;height:.4mm;background:linear-gradient(90deg,transparent,#1e3a8a)}}
.title i:last-child{{transform:scaleX(-1)}}
.title span{{display:inline-block;padding:2px 34px 4px;border-radius:30px;color:#fff;font-size:24px;font-weight:bold;
background:linear-gradient(90deg,#172c6e,#2563eb)}}
.date{{display:flex;justify-content:space-between;font-size:15px}}
p{{margin:8mm 0 0;font-size:22px;line-height:2.15;text-align:justify}}
p b{{color:#172c6e;border-bottom:.3mm dotted #64748b;padding:0 1mm}}
.blank{{display:inline-block;width:35mm;border-bottom:.4mm dotted #111827}}
.wish{{margin-top:4mm;text-indent:18mm}}
.sign{{position:absolute;left:4mm;right:4mm;bottom:2mm;display:flex;justify-content:space-between;font-size:17px}}
.sign span{{min-width:48mm;text-align:center;border-top:.4mm solid #111827;padding-top:1mm}}
</style></head><body><div class='page'>
<div class='outer'></div><div class='inner'></div>
{corners}
{mark}
<div class='content'>
<header>{logo}<h1>{SCHOOL_NAME}</h1>
<div>ডাকঘর: হরিখালী, উপজেলা: সোনাতলা, জেলা: বগুড়া</div>
<div>স্থাপিত: ১৯৪৮ &nbsp;|&nbsp; EIIN: ১১৯৯১৭ &nbsp;|&nbsp; www.harikhalihs.edu.bd</div></header>
<div class='title'><i></i><span>প্রত্যয়ন পত্র</span><i></i></div>
<div class='date'><span>Student ID: {bn(student.id)}</span><span>তারিখ: {bn(today.strftime('%d.%m.%Y'))}</span></div>
<p>এই মর্মে প্রত্যয়ন পত্র প্রদান করছি যে, {_value(name)}, পিতা- {_value(father)}, গ্রামঃ {address('village')},
ডাকঘরঃ {address('post_office')}, উপজেলাঃ {address('sub_district')}, জেলাঃ {address('district')}।
সে অত্র হরিখালী উচ্চ বিদ্যালয়ে {_value(bn(year) if year else '')} শিক্ষাবর্ষে {_value(class_name)} শ্রেণি
“{_value(section)}” শাখায় অধ্যয়নরত {'আছে' if studying else 'ছিল'}। তার রোল নং {_value(bn(_clean(student.roll_number)))}।
তার জন্ম তারিখঃ {birth}।</p>
<p class='wish'>আমি তাহার সাফল্য কামনা করি।</p>
<div class='sign'><span>প্রস্তুতকারী</span><span>প্রধান শিক্ষক</span></div>
</div></div></body></html>"""


def search_page():
    return """<!doctype html><html><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width,initial-scale=1'><title>প্রত্যয়ন পত্র</title>
<style>body{font-family:sans-serif;max-width:360px;margin:30px auto;padding:0 12px}
input,button{width:100%;padding:9px;margin:4px 0 12px;box-sizing:border-box;font-size:15px}
button{background:#1e3a8a;color:#fff;border:0;border-radius:4px}</style></head><body>
<h2>প্রত্যয়ন পত্র</h2>
<form method='get'>Student ID<input name='student_id' type='number' min='1' required>
<button>PDF ডাউনলোড</button></form></body></html>"""


def _message(text, status):
    return HttpResponse(text, status=status, content_type='text/plain; charset=utf-8')


class AttestationCertificateView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_summary='প্রত্যয়ন পত্র (PDF)',
        manual_parameters=[openapi.Parameter('student_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, required=False)],
    )
    def get(self, request):
        student_id = request.query_params.get('student_id')
        if not student_id:
            return HttpResponse(search_page())
        if not student_id.isdigit():
            return _message('student_id অবশ্যই সংখ্যা হবে।', 400)
        student = (Student.objects.select_related('class_name_static', 'section_static', 'guardian_info')
                   .filter(id=student_id).first())
        if not student:
            return _message('এই ID এর কোনো ছাত্র পাওয়া যায়নি।', 404)
        response = HttpResponse(html_to_pdf(render_certificate(student)), content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="Prottoyon_{student.id}.pdf"'
        return response
