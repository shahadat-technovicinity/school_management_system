from django.db import models

from academic_mm_class_and_section.models import AcademicClass, Section


class AdmissionResultSchedule(models.Model):
    """ভর্তি পরীক্ষার ফলাফল কখন থেকে সবাই দেখতে পাবে।"""
    academic_class = models.ForeignKey(AcademicClass, on_delete=models.CASCADE,
                                       related_name='admission_result_schedules')
    section = models.ForeignKey(Section, on_delete=models.CASCADE, null=True, blank=True,
                                related_name='admission_result_schedules',
                                help_text="শুধু নবম শ্রেণিতে; ফাঁকা মানে সব শাখা")
    publish_at = models.DateTimeField(help_text="এই তারিখ-সময় থেকে ফলাফল দেখা যাবে")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-publish_at']

    def __str__(self):
        return f"{self.academic_class} · {self.publish_at:%Y-%m-%d %H:%M}"
