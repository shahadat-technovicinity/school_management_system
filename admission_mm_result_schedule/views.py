from django.utils import timezone
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import generics
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.admissions.models import StudentAdmission

from .models import AdmissionResultSchedule
from .result import result_of
from .serializers import AdmissionResultScheduleSerializer


def _queryset():
    return AdmissionResultSchedule.objects.select_related('academic_class', 'section')


class ScheduleListCreateView(generics.ListCreateAPIView):
    serializer_class = AdmissionResultScheduleSerializer

    def get_queryset(self):
        return _queryset()


class ScheduleDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = _queryset()
    serializer_class = AdmissionResultScheduleSerializer


class PublicAdmissionResultView(APIView):
    """আবেদনকারী Application ID দিয়ে ফলাফল দেখবে; ঠিক করা সময়ের আগে 403।"""
    authentication_classes = []
    permission_classes = [AllowAny]

    @swagger_auto_schema(manual_parameters=[
        openapi.Parameter('application_number', openapi.IN_QUERY, type=openapi.TYPE_STRING, required=True),
    ])
    def get(self, request):
        number = (request.query_params.get('application_number') or '').strip()
        if not number:
            return Response({'detail': 'Application ID দিন।'}, status=400)
        a = (StudentAdmission.objects.select_related('desired_class', 'section')
             .filter(application_number__iexact=number).first())
        if not a:
            return Response({'detail': 'এই Application ID পাওয়া যায়নি।'}, status=404)

        schedules = AdmissionResultSchedule.objects.filter(academic_class_id=a.desired_class_id)
        # নিজ শাখার শিডিউল থাকলে সেটা, নাহলে পুরো ক্লাসেরটা
        schedule = ((a.section_id and schedules.filter(section_id=a.section_id).first())
                    or schedules.filter(section__isnull=True).first())
        if not schedule or not schedule.is_active:
            return Response({'published': False, 'publish_at': None,
                             'detail': 'ফলাফল এখনো প্রকাশ হয়নি।'}, status=403)
        if schedule.publish_at > timezone.now():
            return Response({'published': False,
                             'publish_at': timezone.localtime(schedule.publish_at).isoformat(),
                             'detail': 'ফলাফল এখনো প্রকাশ হয়নি।'}, status=403)

        data = result_of(a)
        if not data:
            return Response({'detail': 'এই আবেদনকারীর ভর্তি পরীক্ষার নম্বর পাওয়া যায়নি।'}, status=404)
        return Response({'published': True, **data})
