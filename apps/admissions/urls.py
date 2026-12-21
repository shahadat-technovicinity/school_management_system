from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.admissions.views.admission_form import (
    AdmissionFormViewSet, AdmissionSlipView, AdmissionAdmitCardView, InternalStudentLookupView,
    MarksListView, MarksBulkView, MarkDetailView, MeritListView, ResultPreviewView, ResultPublishView,
    SeatSlipsView,
)

from apps.admissions.views.bulk_admission import BulkImportAPIView
from apps.admissions.views.lottery_exam import LotteryExamViewSet
from apps.admissions.views.completion import AdmissionCompletionViewSet

router = DefaultRouter()
router.register(r'forms', AdmissionFormViewSet, basename='admission-forms')
# router.register(r'lottery', LotteryExamViewSet, basename='admission-lottery')
router.register(r'completion', AdmissionCompletionViewSet, basename='admission-completion')

urlpatterns = [
    # আবেদনের স্লিপ (আবেদন হলেই) আর অ্যাডমিট কার্ড (selected হলে)
    path('slip/<str:application_number>/', AdmissionSlipView.as_view(), name='admission-slip'),
    path('admit/<str:application_number>/', AdmissionAdmitCardView.as_view(), name='admission-admit'),
    # নবম শ্রেণির জন্য নিজ স্কুলের শিক্ষার্থী খোঁজা
    path('internal-student/', InternalStudentLookupView.as_view(), name='admission-internal-student'),

    # ভর্তি পরীক্ষার নম্বর এন্ট্রি, মেধাতালিকা ও ফলাফল
    path('marks/', MarksListView.as_view(), name='admission-marks'),
    path('marks/bulk/', MarksBulkView.as_view(), name='admission-marks-bulk'),
    path('marks/<int:pk>/', MarkDetailView.as_view(), name='admission-marks-detail'),
    path('merit/', MeritListView.as_view(), name='admission-merit'),
    path('result/preview/', ResultPreviewView.as_view(), name='admission-result-preview'),
    path('result/publish/', ResultPublishView.as_view(), name='admission-result-publish'),

    # ভর্তি পরীক্ষার সিট স্লিপ (A4 এ ৮টা, এক PDF)
    path('seat-slips/', SeatSlipsView.as_view(), name='admission-seat-slips'),

    # Router for the new Architecture API (/api/admissions/...)
    path('', include(router.urls)),

    # Bulk Custom API
    # path('bulk-import/', BulkImportAPIView.as_view(), name='admission-bulk-import'),
]
