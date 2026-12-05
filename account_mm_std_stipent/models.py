from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from accounts_mm_fee_type.models import FeeHead
from apps.students.models import Student


class Stipend(models.Model):
    DURATION_CHOICES = [
        ('lifetime', 'Lifetime'),
        ('fixed', 'Fixed period'),
    ]

    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name='stipends')
    stipend_type_name = models.CharField(
        max_length=100, help_text="কোন কারণে stipend, যেমন: দরিদ্র কোটা, মেধাবৃত্তি",
    )
    apply_to_all = models.BooleanField(default=False, help_text="true হলে সব fee এর জন্য প্রযোজ্য")
    fee_heads = models.ManyToManyField(
        FeeHead, blank=True, related_name='stipends',
        help_text="শুধু সর্বোচ্চ স্তরের (parent) fee type",
    )
    percentage = models.DecimalField(
        max_digits=5, decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01')), MaxValueValidator(Decimal('100'))],
        help_text="100 = free, 50 = half free",
    )
    reason = models.CharField(max_length=255, blank=True)
    duration_type = models.CharField(max_length=10, choices=DURATION_CHOICES, default='lifetime')
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True, help_text="lifetime হলে খালি")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.student} - {self.stipend_type_name} ({self.percentage}%)"