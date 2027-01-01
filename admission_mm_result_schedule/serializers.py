from django.utils import timezone
from rest_framework import serializers

from .models import AdmissionResultSchedule


class AdmissionResultScheduleSerializer(serializers.ModelSerializer):
    class_name = serializers.CharField(source='academic_class.name', read_only=True)
    section_name = serializers.SerializerMethodField()
    is_published = serializers.SerializerMethodField()

    class Meta:
        model = AdmissionResultSchedule
        fields = ['id', 'academic_class', 'class_name', 'section', 'section_name',
                  'publish_at', 'is_active', 'is_published', 'created_at', 'updated_at']
        read_only_fields = ['created_at', 'updated_at']

    def get_section_name(self, obj):
        return obj.section.name if obj.section_id else 'সব শাখা'

    def get_is_published(self, obj):
        return bool(obj.is_active and obj.publish_at <= timezone.now())

    def validate(self, attrs):
        get = lambda k: attrs[k] if k in attrs else getattr(self.instance, k, None)
        cls, section = get('academic_class'), get('section')
        if section and getattr(cls, 'numeric_value', None) != 9:
            raise serializers.ValidationError({'section': 'শাখা শুধু নবম শ্রেণির জন্য।'})
        same = AdmissionResultSchedule.objects.filter(academic_class=cls, section=section)
        if self.instance:
            same = same.exclude(pk=self.instance.pk)
        if same.exists():
            raise serializers.ValidationError('এই ক্লাস/শাখার শিডিউল আগেই আছে, সেটা পরিবর্তন করুন।')
        return attrs
