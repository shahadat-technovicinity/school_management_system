"""
প্রত্যয়ন পত্র (Attestation Certificate)
  - আবেদন: ছাত্র ID দিয়ে, অথবা সব ঘর হাতে পূরণ করে  →  pending
  - অ্যাডমিন: approved / rejected
  - approved হলে ডাউনলোড; ডাউনলোডের পর archived + নথি (Nothi) তে জমা
  - অ্যাডমিন চাইলে আবেদন ছাড়াও ?student_id= দিয়ে সরাসরি ডাউনলোড করতে পারে
"""
import json

from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import generics
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.students.models import Student
from documment_mm_nothi.models import Nothi
from exam_mm_result_archive.views import html_to_pdf

from .models import AttestationApplication
from .serializers import ApplyByIdSerializer, AttestationApplicationSerializer, AttestationStatusSerializer
from .views_certificate import CERTIFICATE_FIELDS, data_from_student, render_certificate


def search_page():
    return """<!doctype html><html><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width,initial-scale=1'><title>প্রত্যয়ন পত্র</title>
<style>body{font-family:sans-serif;max-width:360px;margin:30px auto;padding:0 12px}
input,button{width:100%;padding:9px;margin:4px 0 12px;box-sizing:border-box;font-size:15px}
button{background:#1e3a8a;color:#fff;border:0;border-radius:4px}</style></head><body>
<h2>প্রত্যয়ন পত্র</h2>
<form method='get'>Student ID<input name='student_id' type='number' min='1' required>
<button>PDF ডাউনলোড</button></form></body></html>"""


def _message(text, status):
    return HttpResponse(text, status=status, content_type='text/plain; charset=utf-8')


def _pdf_response(pdf, name):
    response = HttpResponse(pdf, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{name}.pdf"'
    response['Access-Control-Expose-Headers'] = 'Content-Disposition'
    return response


class AttestationCertificateView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_summary='প্রত্যয়ন পত্র সরাসরি ডাউনলোড (PDF)',
        manual_parameters=[openapi.Parameter('student_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, required=False)],
    )
    def get(self, request):
        student_id = request.query_params.get('student_id')
        if not student_id:
            return HttpResponse(search_page())
        if not student_id.isdigit():
            return _message('student_id অবশ্যই সংখ্যা হবে।', 400)
        student = (Student.objects.select_related('class_name_static', 'section_static', 'guardian_info')
                   .filter(id=student_id).first())
        if not student:
            return _message('এই ID এর কোনো ছাত্র পাওয়া যায়নি।', 404)
        pdf = html_to_pdf(render_certificate(data_from_student(student), student))
        return _pdf_response(pdf, f'Prottoyon_{student.id}')


class ApplicationListCreateView(generics.ListCreateAPIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = AttestationApplicationSerializer

    def get_queryset(self):
        queryset = AttestationApplication.objects.all()
        if getattr(self, 'swagger_fake_view', False):
            return queryset.none()
        state = self.request.query_params.get('status')
        # আর্কাইভ হয়ে যাওয়াগুলো শুধু ?status=archived দিলে আসে
        queryset = queryset.filter(status=state) if state else queryset.exclude(status='archived')
        search = (self.request.query_params.get('search') or '').strip()
        if search:
            match = Q(student_name__icontains=search) | Q(serial_no__icontains=search)
            if search.isdigit():
                match |= Q(student_id=int(search))
            queryset = queryset.filter(match)
        return queryset

    @swagger_auto_schema(operation_summary='হাতে সব ঘর পূরণ করে আবেদন')
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)

    @swagger_auto_schema(manual_parameters=[
        openapi.Parameter('status', openapi.IN_QUERY, type=openapi.TYPE_STRING,
                          enum=['pending', 'approved', 'rejected', 'archived']),
        openapi.Parameter('search', openapi.IN_QUERY, type=openapi.TYPE_STRING, description='নাম, serial বা Student ID'),
    ])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class ApplyByIdView(generics.GenericAPIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = ApplyByIdSerializer

    @swagger_auto_schema(operation_summary='শুধু Student ID দিয়ে আবেদন')
    def post(self, request):
        data = self.get_serializer(data=request.data)
        data.is_valid(raise_exception=True)
        application = AttestationApplicationSerializer(data=data.validated_data)
        application.is_valid(raise_exception=True)
        application.save()
        return Response(application.data, status=201)


class ApplicationDetailView(generics.RetrieveUpdateDestroyAPIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = AttestationApplicationSerializer
    queryset = AttestationApplication.objects.all()


class ApplicationStatusView(generics.GenericAPIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = AttestationStatusSerializer
    queryset = AttestationApplication.objects.all()

    def patch(self, request, pk):
        application = self.get_object()
        if application.status == 'archived':
            return Response({'error': 'আর্কাইভ হওয়া আবেদনের status বদলানো যায় না।'}, status=400)
        serializer = self.get_serializer(application, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(AttestationApplicationSerializer(application).data)


def _archive(application_id):
    """একবারই আর্কাইভ হয়: status = archived, আর নথিতে একটা এন্ট্রি।"""
    with transaction.atomic():
        application = AttestationApplication.objects.select_for_update().get(pk=application_id)
        if application.status != 'approved':
            return
        application.status = 'archived'
        application.archived_at = timezone.now()
        application.save(update_fields=['status', 'archived_at'])

        year = str(timezone.localdate().year)
        nothi, _ = Nothi.objects.get_or_create(
            title=f'Prottoyon Archive ({year})', defaults={'academic_year': year, 'description': '[]'})
        try:
            records = json.loads(nothi.description or '[]')
            if not isinstance(records, list):
                records = []
        except ValueError:
            records = []
        record = {'id': application.id, 'serial_no': application.serial_no, 'student_id': application.student_id,
                  'status': application.status}
        for field in CERTIFICATE_FIELDS:
            value = getattr(application, field)
            record[field] = str(value) if value else ''
        records.append(record)
        nothi.description = json.dumps(records, ensure_ascii=False, indent=2)
        nothi.save()


class ApplicationDownloadView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @swagger_auto_schema(operation_summary='অনুমোদিত আবেদনের প্রত্যয়ন পত্র (PDF), তারপর আর্কাইভ')
    def get(self, request, pk):
        application = AttestationApplication.objects.select_related('student').filter(pk=pk).first()
        if not application:
            return _message('আবেদনটি পাওয়া যায়নি।', 404)
        if application.status not in ('approved', 'archived'):
            return _message('আবেদনটি এখনো অনুমোদন হয়নি।', 403)
        data = {field: getattr(application, field) for field in CERTIFICATE_FIELDS}
        # PDF তৈরি সফল হলেই কেবল আর্কাইভ
        pdf = html_to_pdf(render_certificate(data, application.student))
        _archive(application.pk)
        return _pdf_response(pdf, f'Prottoyon_{application.serial_no}')
