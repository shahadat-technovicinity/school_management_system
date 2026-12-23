"""
পুরোনো নিয়মে বসানো grace নতুন নিয়মে আবার হিসাব করে। সার্ভার চালু হলে নিজে থেকে চলে (wsgi.py)।
আসল নম্বর (written/mcq/practical) বদলায় না, শুধু grace, মোট, grade ও পাস/ফেল।
বারবার চললেও সমস্যা নেই: যেটা আগেই ঠিক আছে সেটা আর সেভ হয় না।
live এ একবার ঠিক হয়ে গেলে এই ফাইল আর wsgi.py এর কলটা মুছে দেওয়া যায়।
"""
import logging
import threading

from django.db import connection
from django.db.models import Q

logger = logging.getLogger(__name__)

FIELDS = ('grace_written', 'grace_mcq', 'grace_practical', 'grace_marks', 'total_marks', 'grade', 'gpa',
          'written_status', 'mcq_status', 'practical_status', 'overall_status')


def recalculate_grace_results():
    from .models import StudentExamResult

    results = StudentExamResult.objects.filter(
        Q(grace_marks__gt=0)
        | Q(result_config__grace_written__gt=0)
        | Q(result_config__grace_mcq__gt=0)
        | Q(result_config__grace_practical__gt=0)
    ).select_related(
        'student', 'result_config__exam_routine__subject', 'result_config__exam_routine__academic_class'
    )
    changed = 0
    for result in results:
        before = [getattr(result, f) for f in FIELDS]
        result.calculate_result()
        if [getattr(result, f) for f in FIELDS] != before:
            result.save()
            changed += 1
    return changed


def _run():
    try:
        logger.warning('Grace recalculation done: %s results fixed', recalculate_grace_results())
    except Exception:
        logger.exception('Grace recalculation failed')
    finally:
        connection.close()


def start_in_background():
    threading.Thread(target=_run, daemon=True).start()
