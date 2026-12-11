from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.admissions.views.admission_form import (
    AdmissionFormViewSet, AdmissionSlipView, AdmissionAdmitCardView, InternalStudentLookupView,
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

    # Router for the new Architecture API (/api/admissions/...)
    path('', include(router.urls)),

    # Bulk Custom API
    # path('bulk-import/', BulkImportAPIView.as_view(), name='admission-bulk-import'),
]
