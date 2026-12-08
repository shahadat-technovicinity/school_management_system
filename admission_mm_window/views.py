from django.utils import timezone
from drf_yasg.utils import swagger_auto_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import AdmissionWindow, compute_status
from .serializers import AdmissionStatusSerializer


class AdmissionStatusView(APIView):
    """ফ্রন্টএন্ড এটা দেখে ফর্ম চালু না বন্ধ দেখাবে। লগইন লাগে না।"""
    authentication_classes = []
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_summary="আবেদন এখন চালু কি না",
        responses={200: AdmissionStatusSerializer},
    )
    def get(self, request):
        window = AdmissionWindow.current()
        status = compute_status(window)
        now = timezone.now()
        data = {
            'status': status,                       # open | not_started | closed
            'is_open': status == 'open',
            'message': AdmissionWindow.message_for(status, window),
            'start_at': window.start_at if window else None,
            'end_at': window.end_at if window else None,
            'seconds_to_start': max(0, int((window.start_at - now).total_seconds())) if window else None,
            'seconds_to_end': max(0, int((window.end_at - now).total_seconds())) if window else None,
            'server_time': now,
        }
        return Response(AdmissionStatusSerializer(data).data)