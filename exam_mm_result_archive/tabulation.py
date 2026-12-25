"""
ট্যাবুলেশন শিট (A4 landscape, প্রতি পাতায় ৮ জন, সেকশন অনুযায়ী রোল ক্রমে)।

GET /exam_mm_result_archive/tabulation/                     → ক্লাস/পরীক্ষা/শাখা বাছার পেজ
GET ...?class_id=2&exam_setup_id=33[&section_id=5]&output=html|pdf

শিটে বাবা-মায়ের নাম ও জন্মতারিখ থাকে, তাই লিংকে ?key=... (নিচের LINK_KEY) অথবা শিক্ষক/অফিসের login token লাগে।
LINK_KEY বদলালে পুরোনো লিংক বন্ধ হয়ে যায়।
"""
import hmac
from collections import OrderedDict
from html import escape as e
from types import SimpleNamespace

from django.http import HttpResponse
from django.utils import timezone
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from apps.students.models import Student
from exam_mm_exam_setup.models import ExamSetup
from exam_mm_exmroutine_exmadmit.utils import subject_religion

from .views import (
    ClassSectionResultSummaryView, SCHOOL_NAME, NO_MARKS, _Params, _fm, _roll_key, _who_info,
    html_to_pdf, is_admin_request, load_font_base64,
)

PER_PAGE = 8
LINK_KEY = 'eB-eiGxYawjPfbfqGsefLA'
RELIGION_COL = 'ধর্ম'
FOURTH_COL = '৪র্থ বিষয়'
STAFF_ROLES = ('head master', 'head_master', 'teacher', 'staff')


def _column_of(row):
    if row['is_optional']:
        return FOURTH_COL
    if subject_religion(SimpleNamespace(name=row['subject'])):
        return RELIGION_COL
    return row['subject']


def _cell(row, show_name):
    if row is None:
        return ''
    name = f"<div class='sn'>{e(row['subject'])}</div>" if show_name else ''
    if row.get('no_marks_entry'):
        return f"{name}<b>—</b><div class='m'>নম্বর নেই</div>"
    if row.get('is_absent'):
        return f"{name}<b class='bad'>Ab</b>"
    bad = ' class="bad"' if row['status'] != 'pass' else ''
    return f"{name}<b{bad}>{e(row['grade'] or '-')}</b><div class='m'>{_fm(row['total_marks'])}</div>"


def _gpa_cells(student):
    """(৪র্থ বিষয় ছাড়া GPA, চূড়ান্ত GPA)"""
    s = student['summary']
    if s['overall_status'] == 'absent':
        return '—', "<b class='bad'>Absent</b>"
    if s['overall_status'] != 'pass':
        return '—', f"<b class='bad'>{e(s['overall_grade'])}</b>"
    if s['cgpa'] is None:
        return '—', '—'
    main = [r['gpa'] for r in student['subject_wise_results'] if not r['is_optional']]
    without = min(5.0, sum(main) / len(main)) if main else 0.0
    return f"{without:.2f}", f"<b>{s['cgpa']:.2f}</b>"


def _info_cell(student, profile):
    guardian = getattr(profile, 'guardian_info', None) if profile else None
    dob = getattr(profile, 'date_of_birth', None)
    lines = [
        f"<b>ROLL: {e(str(student['roll_number'] or '-'))}</b> &nbsp; ID: {student['student_id']}",
        f"<b>{e(student['student_name'])}</b>",
        f"পিতা: {e(getattr(guardian, 'father_name', '') or '-')}",
        f"মাতা: {e(getattr(guardian, 'mother_name', '') or '-')}",
        f"জন্ম তারিখ: {dob:%d/%m/%Y}" if dob else 'জন্ম তারিখ: -',
    ]
    return ''.join(f"<div>{line}</div>" for line in lines)


def render_tabulation(students, profiles, exam_title, class_name):
    sections = OrderedDict()
    for st in sorted(students, key=lambda s: (s['section_id'] or 0, _roll_key(s['roll_number']))):
        sections.setdefault(st['section'] or '-', []).append(st)

    printed = timezone.localtime().strftime('%d-%m-%Y')
    pages = []
    for section, group in sections.items():
        columns = []
        for st in group:
            for row in st['subject_wise_results']:
                if _column_of(row) not in columns:
                    columns.append(_column_of(row))
        # ধর্ম আর ৪র্থ বিষয় শেষে
        columns.sort(key=lambda c: (c == FOURTH_COL, c == RELIGION_COL))
        head = ''.join(f'<th>{e(c)}</th>' for c in columns)
        for start in range(0, len(group), PER_PAGE):
            body = ''
            for st in group[start:start + PER_PAGE]:
                by_column = {_column_of(r): r for r in st['subject_wise_results']}
                cells = ''.join(
                    f"<td>{_cell(by_column.get(c), c in (RELIGION_COL, FOURTH_COL))}</td>" for c in columns)
                without, final = _gpa_cells(st)
                body += (f"<tr><td class='info'>{_info_cell(st, profiles.get(st['student_id']))}</td>"
                         f"{cells}<td>{without}</td><td>{final}</td></tr>")
            pages.append(
                f"<h1>{e(SCHOOL_NAME)}</h1><h2>ট্যাবুলেশন শিট — {e(exam_title)}</h2>"
                f"<div class='meta'><span><b>শ্রেণি:</b> {e(class_name)}</span><span><b>শাখা:</b> {e(section)}</span>"
                f"<span><b>ছাত্র:</b> {len(group)}</span><span><b>প্রিন্ট:</b> {printed}</span></div>"
                f"<table><colgroup><col style='width:52mm'></colgroup><thead><tr><th>পরীক্ষার্থীর তথ্য</th>{head}"
                f"<th>GPA (৪র্থ বিষয় ছাড়া)</th><th>GPA</th></tr></thead><tbody>{body}</tbody></table>"
            )

    total = len(pages)
    html_pages = ''.join(
        f"<div class='page'>{page}<div class='sign'><span>প্রস্তুতকারী</span><span>যাচাইকারী</span>"
        f"<span>প্রধান শিক্ষক</span></div><div class='no'>পাতা {i} / {total}</div></div>"
        for i, page in enumerate(pages, 1)
    )
    font = load_font_base64()
    font_css = ("@font-face{font-family:'SolaimanLipi';src:url(data:font/ttf;base64,%s) format('truetype');}" % font
                if font else '')
    return f"""<!doctype html><html><head><meta charset='utf-8'><title>Tabulation Sheet</title><style>{font_css}
@page{{size:A4 landscape;margin:8mm}}
body{{margin:0;font-family:'SolaimanLipi',Arial,sans-serif;font-size:10px;color:#111}}
.page{{position:relative;width:281mm;height:192mm;overflow:hidden;page-break-after:always;margin:0 auto}}
.page:last-child{{page-break-after:auto}}
h1{{text-align:center;margin:0;font-size:18px;line-height:1.1}} h2{{text-align:center;margin:0;font-size:13px}}
.meta{{display:flex;justify-content:space-between;margin:2px 0 3px;font-size:11px}}
table{{width:100%;border-collapse:collapse;table-layout:fixed}}
th,td{{border:1px solid #333;text-align:center;vertical-align:middle;padding:1px 2px;overflow:hidden;word-wrap:break-word}}
th{{background:#e6efe6;height:10mm;font-size:9px;line-height:1.1}}
tbody tr{{height:18mm}}
td.info{{text-align:left;font-size:9px;line-height:1.15;white-space:nowrap}}
td b{{font-size:12px}} td.info b{{font-size:9.5px}}
.m{{font-size:9px;color:#444}} .sn{{font-size:8px;line-height:1}} .bad{{color:#b00000}}
.sign{{position:absolute;bottom:0;left:0;right:30mm;display:flex;justify-content:space-around}}
.sign span{{border-top:1px solid #333;padding:1px 20px 0}}
.no{{position:absolute;bottom:0;right:0}}
@media screen{{body{{background:#ccc}} .page{{background:#fff;padding:8mm;margin:8px auto}}}}
</style></head><body>{html_pages}</body></html>"""


def search_page(key=''):
    setups = (ExamSetup.objects.filter(exam_routines__result_config__isnull=False).distinct()
              .select_related('exam_name', 'academic_class').prefetch_related('sections')
              .order_by('academic_class__numeric_value', '-id'))
    classes, data = OrderedDict(), []
    for s in setups:
        classes[s.academic_class_id] = s.academic_class.name
        data.append({'id': s.id, 'class_id': s.academic_class_id, 'title': f'{s.exam_name.name} ({s.shift})',
                     'sections': [[x.id, x.name] for x in s.sections.all()]})
    import json
    class_options = ''.join(f"<option value='{i}'>{e(n)}</option>" for i, n in classes.items())
    data_js = json.dumps(data).replace('<', '\\u003c')
    return f"""<!doctype html><html><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width,initial-scale=1'><title>ট্যাবুলেশন শিট</title><style>
body{{font-family:Arial,sans-serif;background:#f2f5f2;margin:0;padding:24px}}
form{{max-width:420px;margin:auto;background:#fff;padding:22px;border-radius:10px}}
h2{{margin:0 0 14px;color:#05662f}} label{{display:block;margin:10px 0 4px;font-weight:bold}}
select,button{{width:100%;padding:10px;font-size:15px}} button{{margin-top:12px;border:0;border-radius:6px;
background:#05662f;color:#fff;cursor:pointer}} button.alt{{background:#444}}
</style></head><body><form method='get'>
<h2>ট্যাবুলেশন শিট</h2>
<input type='hidden' name='key' value='{e(key)}'>
<label>ক্লাস</label><select name='class_id' id='c'>{class_options}</select>
<label>পরীক্ষা</label><select name='exam_setup_id' id='x'></select>
<label>শাখা</label><select name='section_id' id='s'></select>
<button name='output' value='html'>দেখুন</button>
<button name='output' value='pdf' class='alt'>PDF ডাউনলোড</button>
</form><script>
var D={data_js},c=document.getElementById('c'),x=document.getElementById('x'),s=document.getElementById('s');
function exams(){{x.innerHTML='';D.filter(function(d){{return d.class_id==c.value}}).forEach(function(d){{
x.add(new Option(d.title,d.id))}});sections()}}
function sections(){{s.innerHTML='';s.add(new Option('সব শাখা',''));var d=D.find(function(d){{return d.id==x.value}});
if(d)d.sections.forEach(function(p){{s.add(new Option(p[1],p[0]))}})}}
c.onchange=exams;x.onchange=sections;exams();
</script></body></html>"""


class TabulationSheetView(APIView):
    authentication_classes = [JWTAuthentication]  # browser এ কোনো ID/password এর বক্স আসে না
    permission_classes = []

    @swagger_auto_schema(manual_parameters=[
        openapi.Parameter('key', openapi.IN_QUERY, type=openapi.TYPE_STRING, description='লিংকের গোপন কোড'),
        openapi.Parameter('class_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER),
        openapi.Parameter('exam_setup_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER),
        openapi.Parameter('section_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, description='না দিলে সব শাখা'),
        openapi.Parameter('output', openapi.IN_QUERY, type=openapi.TYPE_STRING, enum=['html', 'pdf']),
    ])
    def get(self, request):
        q = request.query_params
        if not q.get('class_id') and not q.get('exam_setup_id'):
            return HttpResponse(search_page(q.get('key', '')), content_type='text/html; charset=utf-8')

        has_key = hmac.compare_digest(q.get('key', '').encode(), LINK_KEY.encode())
        if not has_key and not (is_admin_request(request) or _who_info(request)[1].strip().lower() in STAFF_ROLES):
            return HttpResponse('ম্যানেজমেন্টের দেওয়া পুরো লিংক দিয়ে খুলুন।', status=403,
                                content_type='text/plain; charset=utf-8')

        class_id, setup_id = q.get('class_id', ''), q.get('exam_setup_id', '')
        section_id = q.get('section_id') or None
        if not (class_id.isdigit() and setup_id.isdigit() and (section_id is None or section_id.isdigit())):
            return HttpResponse('ক্লাস আর পরীক্ষা বেছে দিন।', status=400, content_type='text/plain; charset=utf-8')

        params = {'class_id': class_id, 'exam_setup_id': setup_id}
        if section_id:
            params['section_id'] = section_id
        resp = ClassSectionResultSummaryView().get(_Params(params))
        if resp.status_code != 200:
            return HttpResponse(resp.data.get('error', 'তথ্য পাওয়া যায়নি।'), status=resp.status_code,
                                content_type='text/plain; charset=utf-8')
        students = resp.data['students']
        if not students:
            return HttpResponse('কোনো ছাত্র পাওয়া যায়নি।', status=404, content_type='text/plain; charset=utf-8')

        profiles = {p.id: p for p in Student.objects.filter(
            id__in=[s['student_id'] for s in students]).select_related('guardian_info')}
        setup = ExamSetup.objects.select_related('exam_name').get(id=setup_id)
        doc = render_tabulation(students, profiles, setup.exam_name.name, resp.data['class'])

        if q.get('output') != 'pdf':
            return HttpResponse(doc, content_type='text/html; charset=utf-8')
        out = HttpResponse(html_to_pdf(doc, landscape=True), content_type='application/pdf')
        out['Content-Disposition'] = (
            f'attachment; filename="Tabulation_class{class_id}_setup{setup_id}_sec{section_id or "all"}.pdf"')
        return out
