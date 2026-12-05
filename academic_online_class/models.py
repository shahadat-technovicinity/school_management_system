from django.db import models
from academic_mm_class_and_section.models import AcademicClass, Section


class FeeType(models.Model):
    name = models.CharField(max_length=100, unique=True)  # Form Fillup, Semester Fee...
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class FeeStructure(models.Model):
    fee_type = models.ForeignKey(FeeType, on_delete=models.PROTECT, related_name="structures")
    academic_class = models.ForeignKey(AcademicClass, on_delete=models.PROTECT)
    section = models.ForeignKey(Section, on_delete=models.PROTECT, null=True, blank=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    start_date = models.DateField()
    last_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["fee_type", "academic_class", "section", "start_date"],
                name="uniq_fee_scope",
            )
        ]