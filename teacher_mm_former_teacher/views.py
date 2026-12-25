from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from django.utils.decorators import method_decorator
from rest_framework import filters, generics
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser

from .models import FormerTeacher
from .serializers import FormerTeacherSerializer


@method_decorator(name='get', decorator=swagger_auto_schema(manual_parameters=[
    openapi.Parameter('type', openapi.IN_QUERY, type=openapi.TYPE_STRING,
                      enum=[value for value, _ in FormerTeacher.TYPE_CHOICES]),
]))
class FormerTeacherListCreateView(generics.ListCreateAPIView):
    """সাবেক শিক্ষকের তালিকা ও নতুন যোগ করা। ?type=head_teacher|teacher|staff, ?search=নাম/পদবি/ফোন"""
    serializer_class = FormerTeacherSerializer
    parser_classes = (MultiPartParser, FormParser)
    filter_backends = [filters.SearchFilter]
    search_fields = ['name', 'designation', 'phone_number']

    def get_queryset(self):
        queryset = FormerTeacher.objects.all()
        kind = self.request.query_params.get('type') if self.request else None
        return queryset.filter(type=kind) if kind else queryset


class FormerTeacherDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = FormerTeacher.objects.all()
    serializer_class = FormerTeacherSerializer
    parser_classes = (MultiPartParser, FormParser, JSONParser)
