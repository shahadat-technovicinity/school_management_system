from rest_framework import serializers


class AdmissionStatusSerializer(serializers.Serializer):
    """আবেদন এখন চালু কি না, তার উত্তরের ছাঁচ (Swagger এও এটাই দেখাবে)।"""
    status = serializers.ChoiceField(choices=['open', 'not_started', 'closed'])
    is_open = serializers.BooleanField()
    message = serializers.CharField(allow_blank=True)
    start_at = serializers.DateTimeField(allow_null=True)
    end_at = serializers.DateTimeField(allow_null=True)
    seconds_to_start = serializers.IntegerField(allow_null=True)   # কাউন্টডাউনের জন্য (সার্ভারের ঘড়ি)
    seconds_to_end = serializers.IntegerField(allow_null=True)
    server_time = serializers.DateTimeField()