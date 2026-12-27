from rest_framework import serializers

from apps.students.models import Student

from .models import AttestationApplication
from .views_certificate import CERTIFICATE_FIELDS, data_from_student

# ID ছাড়া হাতে পূরণ করলে যেগুলো লাগবেই
MANUAL_REQUIRED = ('student_name', 'father_name', 'village', 'post_office', 'upazila', 'district',
                   'academic_year', 'class_name', 'roll_number', 'date_of_birth')


class AttestationApplicationSerializer(serializers.ModelSerializer):
    student_id = serializers.IntegerField(required=False, allow_null=True)

    class Meta:
        model = AttestationApplication
        ref_name = 'AttestationApplication'
        fields = ['id', 'serial_no', 'student_id', *CERTIFICATE_FIELDS, 'status', 'created_at', 'archived_at']
        read_only_fields = ['serial_no', 'status', 'created_at', 'archived_at']
        extra_kwargs = {'student_name': {'required': False}}

    def validate(self, attrs):
        if self.instance:  # অ্যাডমিনের সংশোধন
            attrs.pop('student_id', None)
            return attrs

        student_id = attrs.get('student_id')
        if not student_id:
            missing = [f for f in MANUAL_REQUIRED if not attrs.get(f)]
            if missing:
                raise serializers.ValidationError(
                    {f: 'student_id না দিলে এই ঘরটি পূরণ করতে হবে।' for f in missing})
            return attrs

        student = (Student.objects.select_related('class_name_static', 'section_static', 'guardian_info')
                   .filter(id=student_id).first())
        if not student:
            raise serializers.ValidationError({'student_id': 'এই ID এর কোনো ছাত্র পাওয়া যায়নি।'})
        if AttestationApplication.objects.filter(student=student, status__in=['pending', 'approved']).exists():
            raise serializers.ValidationError(
                {'student_id': 'এই ছাত্রের একটা আবেদন আগে থেকেই জমা আছে।'})
        # নিজে থেকে কিছু লিখলে সেটাই থাকবে, বাকিটা প্রোফাইল থেকে
        for field, value in data_from_student(student).items():
            if not attrs.get(field):
                attrs[field] = value
        return attrs


class ApplyByIdSerializer(serializers.Serializer):
    student_id = serializers.IntegerField(min_value=1, help_text='শুধু নিজের Student ID')

    class Meta:
        ref_name = 'AttestationApplyById'


class AttestationStatusSerializer(serializers.ModelSerializer):
    status = serializers.ChoiceField(choices=['pending', 'approved', 'rejected'])

    class Meta:
        model = AttestationApplication
        ref_name = 'AttestationStatus'
        fields = ['status']
