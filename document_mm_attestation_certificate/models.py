from django.db import models

from apps.students.models import Student


class AttestationApplication(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('archived', 'Archived'),  # ডাউনলোড হয়ে গেছে
    ]

    serial_no = models.CharField(max_length=50, blank=True)
    # ID দিয়ে আবেদন করলে ছাত্রের সাথে যুক্ত থাকে, হাতে পূরণ করলে খালি
    student = models.ForeignKey(Student, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='attestation_applications')

    # সনদে যা ছাপা হয় (আবেদনের সময়ের তথ্য, অ্যাডমিন সংশোধন করতে পারে)
    student_name = models.CharField(max_length=255)
    father_name = models.CharField(max_length=255, blank=True)
    village = models.CharField(max_length=255, blank=True)
    post_office = models.CharField(max_length=255, blank=True)
    upazila = models.CharField(max_length=255, blank=True)
    district = models.CharField(max_length=255, blank=True)
    academic_year = models.CharField(max_length=32, blank=True)
    class_name = models.CharField(max_length=100, blank=True)
    section = models.CharField(max_length=100, blank=True)
    roll_number = models.CharField(max_length=32, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    archived_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.serial_no:
            self.serial_no = f"PR-{self.id:04d}"
            super().save(update_fields=['serial_no'])

    def __str__(self):
        return f"{self.student_name} - {self.serial_no} ({self.status})"
