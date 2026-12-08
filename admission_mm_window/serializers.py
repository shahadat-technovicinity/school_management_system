from rest_framework import serializers

from .models import AdmissionWindow


class AdmissionStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=['open', 'not_started', 'closed'])
    is_open = serializers.BooleanField()
    message = serializers.CharField(allow_blank=True)
    start_at = serializers.DateTimeField(allow_null=True)
    end_at = serializers.DateTimeField(allow_null=True)
    seconds_to_start = serializers.IntegerField(allow_null=True)
    seconds_to_end = serializers.IntegerField(allow_null=True)
    server_time = serializers.DateTimeField()


class AdmissionWindowSerializer(serializers.ModelSerializer):
    class Meta:
        model = AdmissionWindow
        fields = [
            'id', 'start_at', 'end_at', 'is_active',
            'closed_message', 'not_started_message',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
        ref_name = 'AdmissionWindow'

    def validate(self, attrs):
        inst = self.instance
        start = attrs.get('start_at', inst.start_at if inst else None)
        end = attrs.get('end_at', inst.end_at if inst else None)
        if start and end and end <= start:
            raise serializers.ValidationError({'end_at': "শেষের সময় শুরুর সময়ের পরে হতে হবে।"})
        return attrs