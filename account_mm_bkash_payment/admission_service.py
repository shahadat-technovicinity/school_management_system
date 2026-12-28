from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from account_mm_create_fee.models import FeeStructureItem
from apps.admissions.models import StudentAdmission
from account_mm_collect_fee.models import FeeCollection, FeeCollectionItem
from account_mm_collect_fee.views import CollectError

ZERO = Decimal('0')


def get_admission_due(admission, on_date=None):
    """আবেদনকারীর desired_class এর সক্রিয় 'admission' fee, যেগুলো এখনো নেওয়া হয়নি।"""
    today = on_date or timezone.localdate()
    items = (
        FeeStructureItem.objects
        .filter(structure__is_active=True, structure__applies_to='admission',
                structure__academic_class_id=admission.desired_class_id)
        .select_related('structure', 'structure__fee_head', 'fee_head')
        .order_by('structure__valid_until', 'structure_id', 'fee_head__order', 'fee_head_id')
    )
    paid_ids = set(
        FeeCollectionItem.objects.filter(admission=admission).values_list('structure_item_id', flat=True)
    )
    rows = []
    for it in items:
        if it.id in paid_ids or it.amount <= 0:
            continue
        st = it.structure
        head, top = it.fee_head, st.fee_head
        rows.append({
            'item_id': it.id,
            'structure_id': st.id,
            'fee_name': head.name if head.id == top.id else f"{top.name} > {head.name}",
            'amount': it.amount,
            'stipend_percent': ZERO,
            'discount_amount': ZERO,
            'payable': it.amount,
            'valid_from': st.valid_from,
            'due_date': st.valid_until,
            'status': 'overdue' if today > st.valid_until else ('upcoming' if today < st.valid_from else 'due'),
        })
    summary = {
        'count': len(rows),
        'total_amount': sum((r['amount'] for r in rows), ZERO),
        'total_discount': ZERO,
        'total_payable': sum((r['payable'] for r in rows), ZERO),
        'overdue_count': sum(1 for r in rows if r['status'] == 'overdue'),
        'next_due_date': min((r['due_date'] for r in rows), default=None),
    }
    return {'items': rows, 'summary': summary}


@transaction.atomic
def collect_admission_items(admission_id, item_ids, method, payment_date, transaction_id=None, notes=''):
    admission = StudentAdmission.objects.select_for_update().filter(pk=admission_id).first()
    if not admission:
        raise CollectError('আবেদনকারী পাওয়া যায়নি।')
    if admission.admission_status == 'rejected':
        raise CollectError('এই আবেদন বাতিল হয়েছে।')

    due_rows = {r['item_id']: r for r in get_admission_due(admission, payment_date)['items']}
    invalid = [i for i in item_ids if i not in due_rows]
    if invalid:
        raise CollectError(f"এই fee গুলো due না, বা আগেই নেওয়া হয়েছে: {invalid}", 'items')

    chosen = [due_rows[i] for i in item_ids]
    collection = FeeCollection.objects.create(
        student=None, admission=admission,
        total_amount=sum((r['amount'] for r in chosen), ZERO),
        discount_amount=ZERO,
        final_amount=sum((r['payable'] for r in chosen), ZERO),
        payment_method=method, transaction_id=transaction_id,
        payment_date=payment_date, notes=notes, status='paid',
    )
    FeeCollectionItem.objects.bulk_create([
        FeeCollectionItem(
            collection=collection, student=None, admission=admission,
            structure_item_id=r['item_id'], fee_amount=r['amount'],
            stipend_percent=ZERO, discount_amount=ZERO, amount=r['payable'],
        ) for r in chosen
    ])
    # বকেয়া আর না থাকলে payment_status = paid (পরে নিয়ম বদলাতে এই একটা জায়গাই)
    if not get_admission_due(admission, payment_date)['items']:
        admission.payment_status = 'paid'
        changed = ['payment_status', 'last_updated']
        # পুরো ফি জমা হলে pending আবেদন নিজে থেকেই selected।
        # অন্য status (interview/rejected/enrolled) বদলায় না। save() থেকেই selected SMS যায়।
        if admission.admission_status == 'pending':
            admission.admission_status = 'selected'
            changed.append('admission_status')
        admission.save(update_fields=changed)
    return collection
