# ===== apps/admissions/models.py এর জন্য =====
# এই ফাইলটা পুরো models.py বদলাবে না। আপনার models.py এ আরও ক্লাস আছে (PreviousAcademicRecord ইত্যাদি)।
# ওখানে শুধু:
#   ১) ওপরের import লাইনগুলো + STUDENT_MODEL লাইন
#   ২) পুরো StudentAdmission ক্লাস
#   ৩) তার নিচে AdmissionExamMarkss ক্লাস (নতুন, নম্বরের জন্য)
# নিচেরটা দিয়ে বদলান। বাকি ক্লাসগুলো যেমন আছে তেমন রাখুন।

import logging
import threading

from django.db import models, transaction, connection
from django.core.validators import FileExtensionValidator
from academic_mm_class_and_section.models import AcademicClass, Section

# <-- এখানে আপনার Student মডেলের ঠিক নাম বসান: 'অ্যাপের_লেবেল.Student'
STUDENT_MODEL = 'students.Student'


class StudentAdmission(models.Model):
    GENDER_CHOICES = [
        ('male', 'Male'),
        ('female', 'Female'),
        ('other', 'Other'),
    ]

    RELIGION_CHOICES = [
        ('islam', 'Islam'),
        ('hindu', 'Hindu'),
        ('buddhist', 'Buddhist'),
        ('christian', 'Christian'),
        ('other', 'Other'),
        ('not_specified', 'Not Specified'),
    ]

    desired_class = models.ForeignKey(AcademicClass, on_delete=models.PROTECT, verbose_name="Desired Class for Admission")

    student_name_english = models.CharField(max_length=255, verbose_name="Student's Name (English)")
    student_name_bangla = models.CharField(max_length=255, verbose_name="Student's Name (Bangla)", blank=True, null=True)

    birth_registration_number = models.CharField(max_length=100, unique=True, verbose_name="Birth Registration Number")
    date_of_birth = models.DateField(verbose_name="Date of Birth")

    gender = models.CharField(max_length=10, choices=GENDER_CHOICES, verbose_name="Gender")
    religion = models.CharField(max_length=50, choices=RELIGION_CHOICES, verbose_name="Religion")

    profile_picture = models.ImageField(
        upload_to='student_profile_pictures/',
        blank=True,
        null=True,
        validators=[FileExtensionValidator(allowed_extensions=['jpg', 'jpeg', 'png'])],
        help_text="Upload a profile photo (JPG or PNG, Max 1MB)",
        verbose_name="Profile Picture (300x300)"
    )

    admission_date = models.DateField(auto_now_add=True)
    last_updated = models.DateTimeField(auto_now=True)

    # New fields for System Design
    application_number = models.CharField(max_length=50, unique=True, null=True, blank=True)
    admin_form_number = models.CharField(max_length=50, null=True, blank=True)  # For pre-lottery assignment

    ADMISSION_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('interview', 'Interview'),
        ('selected', 'Selected'),
        ('rejected', 'Rejected'),
        ('enrolled', 'Enrolled'),
    ]
    admission_status = models.CharField(max_length=20, choices=ADMISSION_STATUS_CHOICES, default='pending', verbose_name="Admission Status")

    PAYMENT_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('paid', 'Paid'),
        ('failed', 'Failed'),
    ]
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='pending')

    sibling_identification_number = models.CharField(max_length=50, blank=True, null=True)
    additional_comments = models.TextField(blank=True, null=True)

    # Father's Information
    father_name_en = models.CharField(max_length=255)
    father_name_bn = models.CharField(max_length=255)
    father_nid_number = models.CharField(max_length=20)
    father_is_deceased = models.BooleanField(default=False)

    # Mother's Information
    mother_name_en = models.CharField(max_length=255)
    mother_name_bn = models.CharField(max_length=255)
    mother_nid_number = models.CharField(max_length=20)
    mother_is_deceased = models.BooleanField(default=False)

    # Contact Information
    mobile_number = models.CharField(max_length=20)
    whatsapp_available = models.BooleanField(default=False)
    guardian_profession = models.CharField(max_length=255)
    family_annual_income = models.CharField(max_length=100, default=0)

    # Present Address
    present_address_village = models.CharField(max_length=255)
    present_address_post_office = models.CharField(max_length=255)
    present_address_sub_district = models.CharField(max_length=255)
    present_address_district = models.CharField(max_length=255)

    # Permanent Address
    is_permanent_same_as_present = models.BooleanField(default=False)
    permanent_address_village = models.CharField(max_length=255)
    permanent_address_post_office = models.CharField(max_length=255)
    permanent_address_sub_district = models.CharField(max_length=255)
    permanent_address_district = models.CharField(max_length=255)

    # Note: Academic Records and Special Skills are now structurally managed
    # via the connected Priority Models (PreviousAcademicRecord & AdmissionSkillLink)

    # Agreement checkbox
    agreed_to_terms = models.BooleanField(default=False)

    # ===== নতুন ফিল্ড =====
    QUOTA_CHOICES = [
        ('none', 'None'),
        ('sibling', 'Sibling Quota'),
        ('freedom_fighter', "Freedom Fighter's Child Quota"),
        ('disabled', 'Disabled Quota'),
    ]
    quota = models.CharField(max_length=20, choices=QUOTA_CHOICES, default='none', verbose_name="Quota")

    # শুধু নবম শ্রেণির জন্য শাখা
    section = models.ForeignKey(
        Section, on_delete=models.PROTECT, null=True, blank=True,
        related_name='admission_applications', verbose_name="Section / Group (Class 9)"
    )

    # নবম শ্রেণিতে নিজ স্কুলের শিক্ষার্থী হলে তার সাথে সংযোগ
    internal_student = models.OneToOneField(
        STUDENT_MODEL, on_delete=models.PROTECT, null=True, blank=True,
        related_name='admission_application', verbose_name="Internal Student"
    )

    # রেঞ্জ অনুযায়ী ফর্ম নম্বর (Application Number এর সংখ্যা অংশ)
    form_serial = models.PositiveIntegerField(unique=True, null=True, blank=True, editable=False)

    def __str__(self):
        return f"{self.student_name_english} - Admission"

    # ---- SMS: নতুন ফর্ম জমা হলে, আর স্ট্যাটাস selected হলে ----
    @classmethod
    def from_db(cls, db, field_names, values):
        obj = super().from_db(db, field_names, values)
        obj._loaded_status = obj.__dict__.get('admission_status')
        return obj

    def save(self, *args, **kwargs):
        is_new = self._state.adding
        old_status = None if is_new else getattr(self, '_loaded_status', None)
        update_fields = kwargs.get('update_fields')
        super().save(*args, **kwargs)

        new_status = self.admission_status
        self._loaded_status = new_status
        event = None
        if is_new:
            event = 'submitted'
        elif (new_status == 'selected' and old_status not in (None, 'selected')
              and (update_fields is None or 'admission_status' in update_fields)):
            event = 'selected'
        if event:
            pk = self.pk
            transaction.on_commit(lambda: _send_admission_sms_async(pk, event))

    class Meta:
        verbose_name = "Student Admission Form"
        verbose_name_plural = "Student Admission Forms"
        ordering = ['-admission_date']
        db_table = 'student_admission_studentadmission'


# ===== নতুন: ভর্তি পরীক্ষার নম্বর (StudentAdmission ক্লাসের ঠিক নিচে বসবে) =====
class AdmissionExamMarkss(models.Model):
    """ভর্তি পরীক্ষার নম্বর। প্রতি আবেদনের জন্য একটাই।"""
    MAX_BANGLA = 30
    MAX_ENGLISH = 30
    MAX_MATH = 40

    admission = models.OneToOneField(
        StudentAdmission, on_delete=models.CASCADE, related_name='exam_mark'
    )
    bangla = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    english = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    math = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=6, decimal_places=2, default=0, editable=False)
    is_absent = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if self.is_absent:
            self.bangla = self.english = self.math = 0
        self.total = (self.bangla or 0) + (self.english or 0) + (self.math or 0)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.admission_id} - {self.total}"

    class Meta:
        verbose_name = "Admission Exam Mark"
        verbose_name_plural = "Admission Exam Marks"


# ===== ভর্তির SMS (StudentAdmission এর SMS টেমপ্লেট থেকে) =====
# SMS Template এ category = Admission, template_name এই দুটোর একটা হতে হবে।
# টেমপ্লেট না থাকলে SMS যাবে না। লেখায় {name} আর {application_number} বসানো যাবে।
_ADMISSION_SMS_TEMPLATE_NAMES = {
    'submitted': 'Admission Submitted',
    'selected': 'Admission Selected',
}
_sms_logger = logging.getLogger(__name__)


def _send_admission_sms(pk, event):
    from communication_canter_sms_template.models import SMSTemplate
    from communication_center_sentsms.models import SMSHistory
    from communication_center_sentsms.sms import send_sms_net_bd

    template = SMSTemplate.objects.filter(
        category='Admission', template_name__iexact=_ADMISSION_SMS_TEMPLATE_NAMES[event]
    ).first()
    if not template:
        return
    admission = StudentAdmission.objects.filter(pk=pk).first()
    phone = (admission.mobile_number or '').strip() if admission else ''
    if not phone:
        return

    name = admission.student_name_bangla or admission.student_name_english or ''
    message = (template.template_content
               .replace('{name}', name)
               .replace('{application_number}', admission.application_number or ''))

    ok, res = send_sms_net_bd(phone, message=message)
    SMSHistory.objects.create(
        student=None, template=template, phone_number=phone, message=message,
        request_id=str((res.get('data') or {}).get('request_id', '')) if ok else None,
        status='SUCCESS' if ok else 'FAILED',
        error_message=None if ok else str(res.get('msg', 'SMS Delivery Failed')),
    )


def _send_admission_sms_async(pk, event):
    """আলাদা থ্রেডে পাঠায়: SMS ধীর বা বন্ধ থাকলেও ফর্ম জমা/স্ট্যাটাস বদল আটকাবে না।"""
    def run():
        try:
            _send_admission_sms(pk, event)
        except Exception:
            _sms_logger.exception('Admission SMS failed (pk=%s, event=%s)', pk, event)
        finally:
            connection.close()
    threading.Thread(target=run, daemon=True).start()
