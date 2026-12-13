import re

from django.db import IntegrityError, transaction
from django.db.models import Max, Q
from rest_framework import serializers

from apps.admissions.models import StudentAdmission
from apps.admissions.models.student_admission import AdmissionExamMarkss
from apps.admissions.models import PreviousAcademicRecord, AdmissionSkill, AdmissionSkillLink


# ===== ফর্ম নম্বর (Application Number) এর রেঞ্জ =====
APPLICATION_PREFIX = 'APP-2025-'
OVERFLOW_START = 1501                      # রেঞ্জ ভরে গেলে এখান থেকে শুরু

CLASS_RANGES = {                           # শ্রেণির numeric_value => (শুরু, শেষ)
    6: (1, 400),
    7: (401, 450),
    8: (451, 500),
}
NINE_RANGES = {                            # নবম শ্রেণি: শাখার নাম (হুবহু, বাংলায়) => (শুরু, শেষ)
    'বিজ্ঞান': (501, 650),
    'মানবিক': (651, 800),
    'ফুড প্রসেসিং এন্ড প্রিজার্ভেশন': (801, 900),
    'এপারেল ম্যানুফেকচারিং বেসিকস': (901, 1500),
}


def _norm(name):
    return ' '.join((name or '').split())


def _taken(n):
    return StudentAdmission.objects.filter(
        Q(form_serial=n) | Q(application_number=f"{APPLICATION_PREFIX}{n:04d}")
    ).exists()


def _next_in(lo, hi):
    """lo..hi এর ভেতরে পরের ফাঁকা নম্বর; ভরে গেলে None। hi=None মানে শেষ নেই।"""
    qs = StudentAdmission.objects.filter(form_serial__gte=lo)
    if hi is not None:
        qs = qs.filter(form_serial__lte=hi)
    last = qs.aggregate(m=Max('form_serial'))['m']
    n = (last + 1) if last else lo
    while (hi is None or n <= hi) and _taken(n):
        n += 1
    return n if (hi is None or n <= hi) else None


def _range_for(academic_class, section):
    n = academic_class.numeric_value
    if n in CLASS_RANGES:
        return CLASS_RANGES[n]
    if n == 9 and section is not None:
        return NINE_RANGES[_norm(section.name)]
    return (OVERFLOW_START, None)


# ===== বাংলা ঘরে শুধু বাংলা =====
_BANGLA_ONLY = re.compile(r'^[ঀ-৿‌‍\s.\-]+$')


def _bangla_only(value):
    if not value or not _BANGLA_ONLY.match(value):
        raise serializers.ValidationError("এই ঘরে শুধু বাংলায় লিখুন।")
    return value


_RELIGION_MAP = {'islam': 'islam', 'hindu': 'hindu', 'christian': 'christian',
                 'buddhism': 'buddhist', 'others': 'other'}


def _internal_defaults(st):
    """নিজ স্কুলের শিক্ষার্থীর (Student মডেল, শুধু পড়া) তথ্য থেকে আবেদনের ঘরের ডিফল্ট মান।"""
    d = {
        'student_name_english': st.full_name,
        'student_name_bangla': st.full_name_bn,
        'birth_registration_number': st.birth_certificate_number,
        'date_of_birth': st.date_of_birth.isoformat() if st.date_of_birth else None,
        'gender': st.gender,
        'religion': _RELIGION_MAP.get(st.religion or '', 'not_specified'),
        'mobile_number': st.primary_contact_number,
    }
    g = getattr(st, 'guardian_info', None)
    if g is not None:
        d.update({
            'father_name_en': g.father_name, 'father_name_bn': g.father_name_bn,
            'father_nid_number': g.father_nid_or_birth_certificate,
            'mother_name_en': g.mother_name, 'mother_name_bn': g.mother_name_bn,
            'mother_nid_number': g.mother_nid_or_birth_certificate,
            'guardian_profession': g.father_occupation or g.guardian_occupation,
        })
        for k in ('present', 'permanent'):
            for part in ('village', 'post_office', 'sub_district', 'district'):
                d[f'{k}_address_{part}'] = getattr(g, f'{k}_address_{part}', None)
    return {k: v for k, v in d.items() if v not in (None, '')}


class PreviousAcademicRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = PreviousAcademicRecord
        exclude = ('admission',)


class StudentAdmissionSerializer(serializers.ModelSerializer):
    skills = serializers.ListField(
        child=serializers.CharField(max_length=50),
        write_only=True,
        required=False
    )
    skill_names = serializers.SerializerMethodField(read_only=True)
    section_name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = StudentAdmission
        fields = '__all__'
        read_only_fields = ('application_number', 'admin_form_number', 'admission_status',
                            'payment_status', 'form_serial')
        extra_kwargs = {
            # বাংলা নাম আর ছবি বাধ্যতামূলক
            'student_name_bangla': {'required': True, 'allow_null': False, 'allow_blank': False},
            'profile_picture': {'required': False, 'allow_null': False},   # নিজ স্কুলের হলে স্টুডেন্টের ছবি নেওয়া হয়
            'family_annual_income': {'required': True},
            # নিচের দুটোর ডুপ্লিকেট বার্তা নিচে নিজেরা দিচ্ছি (আগের Application ID সহ)
            'birth_registration_number': {'validators': []},
            'internal_student': {'required': False, 'allow_null': True, 'validators': []},
        }

    def get_skill_names(self, obj):
        return [link.skill.name for link in obj.skills.all()]

    def get_section_name(self, obj):
        return obj.section.name if obj.section_id else None

    # ---------- নিজ স্কুলের শিক্ষার্থী: তথ্য আগে থেকেই আছে, আবার লিখতে হয় না ----------
    def to_internal_value(self, data):
        pk = data.get('internal_student') if hasattr(data, 'get') else None
        if self.instance is None and pk not in (None, '', 0, '0'):
            Student = StudentAdmission._meta.get_field('internal_student').related_model
            st = (Student.objects.select_related('guardian_info').filter(pk=pk).first()
                  if hasattr(Student, 'guardian_info') else Student.objects.filter(pk=pk).first())
            if st is not None:
                from django.http import QueryDict
                if isinstance(data, QueryDict):
                    new = QueryDict('', mutable=True)
                    new.update(data)          # ফাইল ডিপকপি এড়াতে update
                    data = new
                else:
                    data = dict(data)
                defaults = _internal_defaults(st)
                defaults.setdefault('family_annual_income', '0')
                defaults['is_permanent_same_as_present'] = False
                for k, v in defaults.items():
                    if k not in data or data.get(k) in (None, ''):
                        data[k] = v
        return super().to_internal_value(data)

    # ---------- ফিল্ড ভ্যালিডেশন ----------
    def validate_student_name_bangla(self, value):
        return _bangla_only(value)

    def validate_father_name_bn(self, value):
        return _bangla_only(value)

    def validate_mother_name_bn(self, value):
        return _bangla_only(value)

    def validate_birth_registration_number(self, value):
        qs = StudentAdmission.objects.filter(birth_registration_number=value)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        existing = qs.first()
        if existing:
            raise serializers.ValidationError(
                f"এই জন্মনিবন্ধন নম্বরে আগেই আবেদন করা হয়েছে। Application ID: {existing.application_number}"
            )
        return value

    # ---------- সব ঘর মিলিয়ে ভ্যালিডেশন ----------
    def validate(self, attrs):
        inst = self.instance
        creating = inst is None

        if creating and not attrs.get('agreed_to_terms'):
            raise serializers.ValidationError({'agreed_to_terms': "শর্তে সম্মত হতে হবে।"})

        touched = creating or any(k in attrs for k in ('desired_class', 'section', 'internal_student'))
        if not touched:
            return attrs

        cls = attrs.get('desired_class', inst.desired_class if inst else None)
        section = attrs['section'] if 'section' in attrs else (inst.section if inst else None)
        internal = attrs['internal_student'] if 'internal_student' in attrs else (inst.internal_student if inst else None)
        is_nine = cls is not None and cls.numeric_value == 9

        if is_nine:
            if section is None:
                raise serializers.ValidationError({'section': "নবম শ্রেণিতে আবেদনের জন্য শাখা বাছাই করতে হবে।"})
            if _norm(section.name) not in NINE_RANGES:
                raise serializers.ValidationError({'section': "এই শাখায় ভর্তির আবেদন নেওয়া হয় না।"})
        else:
            attrs['section'] = None
            if internal is not None:
                raise serializers.ValidationError(
                    {'internal_student': "শুধু নবম শ্রেণির আবেদনে নিজ স্কুলের শিক্ষার্থী নির্বাচন করা যায়।"})

        if creating and not attrs.get('profile_picture') and not (internal is not None and getattr(internal, 'photo', None)):
            raise serializers.ValidationError({'profile_picture': "ছবি দিতে হবে।"})

        if internal is not None:
            klass = getattr(internal, 'class_name_static', None)
            if klass is None or klass.numeric_value != 8 or getattr(internal, 'status', 'active') != 'active':
                raise serializers.ValidationError(
                    {'internal_student': "শুধু এই স্কুলের অষ্টম শ্রেণির চালু শিক্ষার্থী নির্বাচন করা যাবে।"})
            dup = StudentAdmission.objects.filter(internal_student=internal)
            if inst is not None:
                dup = dup.exclude(pk=inst.pk)
            existing = dup.first()
            if existing:
                raise serializers.ValidationError(
                    {'internal_student': f"এই শিক্ষার্থীর আবেদন আগেই জমা হয়েছে। Application ID: {existing.application_number}"})
        return attrs

    # ---------- তৈরি ----------
    def create(self, validated_data):
        academic_data = validated_data.pop('previous_academic_record', None)
        skills_data = validated_data.pop('skills', [])

        st = validated_data.get('internal_student')
        if not validated_data.get('profile_picture') and st is not None and st.photo:
            from django.core.files.base import ContentFile
            import os
            with st.photo.open('rb') as fh:
                validated_data['profile_picture'] = ContentFile(fh.read(), name=os.path.basename(st.photo.name))

        lo, hi = _range_for(validated_data['desired_class'], validated_data.get('section'))

        with transaction.atomic():
            admission = None
            for attempt in range(5):
                serial = _next_in(lo, hi)
                if serial is None:                       # রেঞ্জ ভরে গেছে
                    serial = _next_in(OVERFLOW_START, None)
                try:
                    with transaction.atomic():
                        admission = StudentAdmission.objects.create(
                            form_serial=serial,
                            application_number=f"{APPLICATION_PREFIX}{serial:04d}",
                            **validated_data,
                        )
                    break
                except IntegrityError:
                    if attempt == 4:
                        raise

            if academic_data:
                PreviousAcademicRecord.objects.create(admission=admission, **academic_data)

            for skill_name in skills_data:
                skill_obj, created = AdmissionSkill.objects.get_or_create(name=skill_name.strip())
                AdmissionSkillLink.objects.create(admission=admission, skill=skill_obj)

        return admission

    def update(self, instance, validated_data):
        academic_data = validated_data.pop('previous_academic_record', None)
        skills_data = validated_data.pop('skills', None)

        # Update main fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        # Update academic data
        if academic_data is not None:
            if hasattr(instance, 'previous_academic_record'):
                for attr, val in academic_data.items():
                    setattr(instance.previous_academic_record, attr, val)
                instance.previous_academic_record.save()
            else:
                PreviousAcademicRecord.objects.create(admission=instance, **academic_data)

        # Update skills
        if skills_data is not None:
            instance.skills.all().delete()
            for skill_name in skills_data:
                skill_obj, created = AdmissionSkill.objects.get_or_create(name=skill_name.strip())
                AdmissionSkillLink.objects.create(admission=instance, skill=skill_obj)

        return instance


class ChangeStatusSerializer(serializers.Serializer):
    """Validate the manual status change payload for AdmissionFormViewSet.change_status."""
    STATUS_CHOICES = StudentAdmission.ADMISSION_STATUS_CHOICES

    status = serializers.ChoiceField(
        choices=STATUS_CHOICES,
        help_text="Manually set the admission status "
                  "(pending, interview, selected, rejected, enrolled).",
    )


# ===== ভর্তি পরীক্ষার নম্বর ও ফলাফল =====
MAX_MARKS = {
    'bangla': AdmissionExamMarkss.MAX_BANGLA,
    'english': AdmissionExamMarkss.MAX_ENGLISH,
    'math': AdmissionExamMarkss.MAX_MATH,
}


class MarkInputSerializer(serializers.Serializer):
    admission = serializers.IntegerField(required=False, help_text='আবেদনের id')
    application_number = serializers.CharField(required=False, help_text='অথবা Application ID (APP-2025-0501)')
    bangla = serializers.DecimalField(max_digits=5, decimal_places=2, required=False, min_value=0)
    english = serializers.DecimalField(max_digits=5, decimal_places=2, required=False, min_value=0)
    math = serializers.DecimalField(max_digits=5, decimal_places=2, required=False, min_value=0)
    is_absent = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        if not attrs.get('admission') and not attrs.get('application_number'):
            raise serializers.ValidationError('admission অথবা application_number দিন।')
        if not attrs.get('is_absent'):
            errors = {}
            for f, mx in MAX_MARKS.items():
                v = attrs.get(f)
                if v is None:
                    errors[f] = 'নম্বর দিন (অনুপস্থিত হলে is_absent দিন)।'
                elif v > mx:
                    errors[f] = f'সর্বোচ্চ {mx} এর বেশি হবে না।'
            if errors:
                raise serializers.ValidationError(errors)
        return attrs


class BulkMarksSerializer(serializers.Serializer):
    marks = MarkInputSerializer(many=True)


class MarkPatchSerializer(serializers.Serializer):
    bangla = serializers.DecimalField(max_digits=5, decimal_places=2, required=False, min_value=0)
    english = serializers.DecimalField(max_digits=5, decimal_places=2, required=False, min_value=0)
    math = serializers.DecimalField(max_digits=5, decimal_places=2, required=False, min_value=0)
    is_absent = serializers.BooleanField(required=False)

    def validate(self, attrs):
        for f, mx in MAX_MARKS.items():
            if f in attrs and attrs[f] > mx:
                raise serializers.ValidationError({f: f'সর্বোচ্চ {mx} এর বেশি হবে না।'})
        return attrs


class ResultInputSerializer(serializers.Serializer):
    desired_class = serializers.IntegerField(help_text='ক্লাসের id')
    section = serializers.IntegerField(required=False, allow_null=True, help_text='নবম শ্রেণিতে শাখার id')
    seats = serializers.IntegerField(min_value=0, help_text='কতজনকে ইন্টারভিউয়ে ডাকা হবে')
