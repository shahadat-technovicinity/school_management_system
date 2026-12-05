from django.db.models import Q
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import generics

from .models import Stipend
from .serializers import StipendSerializer


class StipendListCreateView(generics.ListCreateAPIView):
    serializer_class = StipendSerializer
    pagination_class = None

    @swagger_auto_schema(manual_parameters=[
        openapi.Parameter('student', openapi.IN_QUERY, type=openapi.TYPE_INTEGER),
        openapi.Parameter('stipend_type_name', openapi.IN_QUERY, type=openapi.TYPE_STRING,
                          description="নামের অংশ দিয়ে খোঁজা যায়"),
        openapi.Parameter('fee_head', openapi.IN_QUERY, type=openapi.TYPE_INTEGER),
        openapi.Parameter('is_active', openapi.IN_QUERY, type=openapi.TYPE_BOOLEAN),
        openapi.Parameter('active_on', openapi.IN_QUERY, type=openapi.TYPE_STRING, format=openapi.FORMAT_DATE,
                          description="এই তারিখে চালু আছে এমন stipend"),
    ])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Stipend.objects.none()
        qs = Stipend.objects.select_related(
            'student', 'student__class_name_static', 'student__section_static'
        ).prefetch_related('fee_heads')
        p = self.request.query_params
        if p.get('student'):
            qs = qs.filter(student_id=p['student'])
        if p.get('stipend_type_name'):
            qs = qs.filter(stipend_type_name__icontains=p['stipend_type_name'])
        if p.get('fee_head'):
            qs = qs.filter(Q(apply_to_all=True) | Q(fee_heads__id=p['fee_head'])).distinct()
        if p.get('is_active') is not None:
            qs = qs.filter(is_active=p['is_active'].lower() in ('1', 'true', 'yes'))
        if p.get('active_on'):
            d = p['active_on']
            qs = qs.filter(start_date__lte=d).filter(Q(end_date__isnull=True) | Q(end_date__gte=d))
        return qs


class StipendDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Stipend.objects.select_related(
        'student', 'student__class_name_static', 'student__section_static'
    ).prefetch_related('fee_heads')
    serializer_class = StipendSerializer