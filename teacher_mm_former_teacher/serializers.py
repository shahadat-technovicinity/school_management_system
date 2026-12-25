from rest_framework import serializers

from .models import FormerTeacher


class FormerTeacherSerializer(serializers.ModelSerializer):
    type_display = serializers.CharField(source='get_type_display', read_only=True)

    class Meta:
        model = FormerTeacher
        fields = ['id', 'photo', 'type', 'type_display', 'name', 'designation',
                  'from_date', 'to_date', 'phone_number', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']
        ref_name = 'FormerTeacher'

    def validate(self, attrs):
        start = attrs.get('from_date', getattr(self.instance, 'from_date', None))
        end = attrs.get('to_date', getattr(self.instance, 'to_date', None))
        if start and end and end < start:
            raise serializers.ValidationError({'to_date': 'শেষের তারিখ শুরুর তারিখের আগে হতে পারবে না।'})
        return attrs
