"""
Admin এর জন্য: কোন পরীক্ষার কোন ক্লাস, শাখা ও বিষয়ে কতজনের নম্বর উঠেছে।
শুধু সংখ্যা দেখায়, কোনো নম্বর দেখায় না। ব্রাউজারে সরাসরি লিংক খুলেই দেখা যায়।
"""
from collections import defaultdict
from html import escape

from django.http import HttpResponse
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.students.models import Student
from exam_mm_exmroutine_exmadmit.models import ExamsRoutine
from exam_mm_exmroutine_exmadmit.utils import student_takes_subject
from .models import StudentExamResult


def entry_status_rows(exam_id=None):
    routines = (ExamsRoutine.objects
                .select_related('exam_name', 'academic_class', 'subject', 'exam_setup')
                .prefetch_related('exam_setup__sections'))
    if exam_id:
        routines = routines.filter(exam_name_id=exam_id)
    routines = list(routines)

    students = defaultdict(list)     # (class, section) => ছাত্র
    for s in Student.objects.filter(
            class_name_static_id__in={r.academic_class_id for r in routines}).select_related('section_static'):
        students[(s.class_name_static_id, s.section_static_id)].append(s)

    entered = defaultdict(set)       # routine => যাদের নম্বর উঠেছে
    for routine_id, student_id in StudentExamResult.objects.filter(
            result_config__exam_routine__in=routines
    ).values_list('result_config__exam_routine_id', 'student_id'):
        entered[routine_id].add(student_id)

    rows = []
    for r in routines:
        if r.exam_setup:
            sections = [(s.id, s.name) for s in r.exam_setup.sections.all()]
        else:
            sections = sorted({(sec, ss[0].section_static.name if sec else '-')
                               for (cls, sec), ss in students.items() if cls == r.academic_class_id},
                              key=lambda x: x[1])
        for section_id, section_name in sections:
            eligible = [s for s in students.get((r.academic_class_id, section_id), [])
                        if student_takes_subject(s, r.subject)]
            if not eligible:
                continue
            done = sum(1 for s in eligible if s.id in entered[r.id])
            rows.append({
                'exam_id': r.exam_name_id, 'exam': r.exam_name.name,
                'class': r.academic_class.name, 'class_number': r.academic_class.numeric_value,
                'section': section_name, 'subject': r.subject.name,
                'total': len(eligible), 'entered': done, 'remaining': len(eligible) - done,
                'status': 'complete' if done == len(eligible) else ('partial' if done else 'none'),
            })
    rows.sort(key=lambda x: (x['exam'], x['class_number'], x['section'], x['subject']))
    return rows


def _html(rows):
    label = {'complete': 'সম্পূর্ণ', 'partial': 'আংশিক', 'none': 'ওঠেনি'}
    body = ''.join(
        f"<tr class='{x['status']}'><td>{escape(x['exam'])}</td><td>{escape(x['class'])}</td>"
        f"<td>{escape(x['section'])}</td><td>{escape(x['subject'])}</td><td>{x['total']}</td>"
        f"<td>{x['entered']}</td><td>{x['remaining']}</td><td>{label[x['status']]}</td></tr>"
        for x in rows)
    count = {k: sum(1 for x in rows if x['status'] == k) for k in label}
    return f"""<!doctype html><html lang="bn"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>নম্বর আপলোডের অবস্থা</title><style>
body{{font-family:'Noto Sans Bengali','Nirmala UI',Arial,sans-serif;margin:14px;color:#111}}
h2{{margin:0 0 8px;text-align:center}} .bar{{display:flex;gap:10px;flex-wrap:wrap;justify-content:center;margin-bottom:10px}}
input,select{{font:inherit;padding:7px 10px;border:1px solid #bbb;border-radius:6px}}
table{{width:100%;border-collapse:collapse}} th,td{{border:1px solid #bbb;padding:6px;text-align:center}}
th{{background:#14532d;color:#fff;position:sticky;top:0}}
tr.complete td{{background:#e3f7e8}} tr.partial td{{background:#fff6d6}} tr.none td{{background:#fde8e8}}
</style></head><body><h2>নম্বর আপলোডের অবস্থা</h2>
<div class="bar"><span>সম্পূর্ণ: <b>{count['complete']}</b></span><span>আংশিক: <b>{count['partial']}</b></span>
<span>ওঠেনি: <b>{count['none']}</b></span></div>
<div class="bar"><input id="q" placeholder="ক্লাস / শাখা / বিষয় খুঁজুন">
<select id="s"><option value="">সব অবস্থা</option><option value="complete">সম্পূর্ণ</option>
<option value="partial">আংশিক</option><option value="none">ওঠেনি</option></select></div>
<table><thead><tr><th>পরীক্ষা</th><th>ক্লাস</th><th>শাখা</th><th>বিষয়</th><th>মোট ছাত্র</th>
<th>নম্বর উঠেছে</th><th>বাকি</th><th>অবস্থা</th></tr></thead><tbody>{body}</tbody></table>
<script>
function f(){{var t=q.value.toLowerCase();document.querySelectorAll('tbody tr').forEach(function(r){{
r.hidden=!(r.textContent.toLowerCase().includes(t)&&(!s.value||r.className===s.value))}})}}
q.oninput=f;s.onchange=f;
</script></body></html>"""


class MarksEntryStatusView(APIView):
    """?exam=ID (ঐচ্ছিক), ?output=json দিলে JSON; না দিলে পেজ।"""
    authentication_classes = []

    def get(self, request):
        exam_id = request.query_params.get('exam')
        rows = entry_status_rows(int(exam_id) if exam_id and exam_id.isdigit() else None)
        if request.query_params.get('output') == 'json':
            return Response({'count': len(rows), 'results': rows})
        return HttpResponse(_html(rows), content_type='text/html; charset=utf-8')
