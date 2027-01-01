"""রোল (মেধাক্রম) ও ফলাফল হিসাব। admission-result-frontend এর রেজাল্ট শিটের একই নিয়ম।"""
import re

from apps.admissions.models import StudentAdmission

# ষষ্ঠ শ্রেণি: (শাখা, রোল থেকে, রোল পর্যন্ত)। এর পরের সবাই Not Selected।
# এই নিয়ম বদলালে admission-result-frontend/config.js এও বদলাতে হবে।
CLASS6_SECTIONS = [('বকুল', 1, 55), ('গোলাপ', 56, 110), ('হাসনা হেনা', 111, 165)]
CLASS9_SEATS = {'বিজ্ঞান': 55, 'মানবিক': 55}
CLASS9_OTHER_SEATS = 40


def _natural(text):
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r'(\d+)', text or '')]


def _placement(class_number, rank, section_name):
    if class_number == 6:
        return next((n for n, lo, hi in CLASS6_SECTIONS if lo <= rank <= hi), 'Not Selected')
    if class_number in (7, 8):
        return 'Selected'
    if class_number == 9:
        seats = CLASS9_SEATS.get((section_name or '').strip(), CLASS9_OTHER_SEATS)
        return 'Selected' if rank <= seats else 'Not Selected'
    return section_name or ''


def result_of(admission):
    """একজনের ফলাফল; নম্বর দেওয়া না থাকলে None।"""
    cls = admission.desired_class
    number = cls.numeric_value
    # enrolled সহ সবাই ধরা হয়, যাতে কেউ ভর্তি হলে অন্যদের রোল না বদলায়
    qs = (StudentAdmission.objects.select_related('exam_mark')
          .filter(desired_class_id=cls.pk, exam_mark__isnull=False))
    if number == 9:
        qs = qs.filter(section_id=admission.section_id)
    rows = sorted(qs, key=lambda a: (a.exam_mark.is_absent,
                                     0 if a.exam_mark.is_absent else -a.exam_mark.total,
                                     _natural(a.application_number)))
    for position, a in enumerate(rows, 1):
        if a.pk != admission.pk:
            continue
        m = a.exam_mark
        section = admission.section.name if admission.section_id else None
        if m.is_absent:
            rank, result = None, ('Not Selected' if number in (6, 9) else '')
        else:
            rank, result = position, _placement(number, position, section)
        return {
            'application_number': a.application_number,
            'name_english': a.student_name_english,
            'name_bangla': a.student_name_bangla,
            'class_name': cls.name,
            'section': section,
            'is_absent': m.is_absent,
            'rank': rank,
            'bangla': m.bangla,
            'english': m.english,
            'math': m.math,
            'total': m.total,
            'result': result,
        }
    return None
