from django.db import models
from django.db.models import Q


class FeeCollection(models.Model):
    PAYMENT_METHOD_CHOICES = [
        ('cash', 'Cash'),
        ('card', 'Card'),
        ('mobile_banking', 'Mobile Banking'),
        ('bank_transfer', 'Bank Transfer'),
    ]
    STATUS_CHOICES = [('paid', 'Paid')]

    # ছাত্র অথবা আবেদনকারী: ঠিক একটা থাকবে
    student = models.ForeignKey(
        'students.Student', on_delete=models.PROTECT, related_name='fee_collections',
        null=True, blank=True,
    )
    admission = models.ForeignKey(
        'admissions.StudentAdmission', on_delete=models.PROTECT, related_name='fee_collections',
        null=True, blank=True,
    )
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    final_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES)
    transaction_id = models.CharField(max_length=100, blank=True, null=True)
    payment_date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='paid')
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['transaction_id'],
                condition=Q(transaction_id__isnull=False) & ~Q(transaction_id=''),
                name='uniq_collection_transaction_id',
            ),
            models.CheckConstraint(
                check=(Q(student__isnull=False, admission__isnull=True)
                       | Q(student__isnull=True, admission__isnull=False)),
                name='collection_student_xor_admission',
            ),
        ]

    def __str__(self):
        return f"{self.student or self.admission} - {self.final_amount}"


class FeeCollectionItem(models.Model):
    collection = models.ForeignKey(FeeCollection, on_delete=models.CASCADE, related_name='items')
    student = models.ForeignKey(
        'students.Student', on_delete=models.PROTECT, related_name='fee_collection_items',
        null=True, blank=True,
    )
    admission = models.ForeignKey(
        'admissions.StudentAdmission', on_delete=models.PROTECT, related_name='fee_collection_items',
        null=True, blank=True,
    )
    structure_item = models.ForeignKey(
        'account_mm_create_fee.FeeStructureItem', on_delete=models.PROTECT, related_name='collections',
    )
    fee_amount = models.DecimalField(max_digits=10, decimal_places=2)       # fee-র মূল টাকা
    stipend_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    amount = models.DecimalField(max_digits=10, decimal_places=2)           # আসলে যা নেওয়া হলো

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['student', 'structure_item'], name='uniq_student_fee_item'),
            models.UniqueConstraint(fields=['admission', 'structure_item'], name='uniq_admission_fee_item'),
        ]

    def __str__(self):
        return f"{self.structure_item} - {self.amount}"
