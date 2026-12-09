from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.admissions.views.admission_form import (
    AdmissionFormViewSet, AdmissionSlipView, AdmissionCopyView,
)

from apps.admissions.views.bulk_admission import BulkImportAPIView
from apps.admissions.views.lottery_exam import LotteryExamViewSet
from apps.admissions.views.completion import AdmissionCompletionViewSet

router = DefaultRouter()
router.register(r'forms', AdmissionFormViewSet, basename='admission-forms')
# router.register(r'lottery', LotteryExamViewSet, basename='admission-lottery')
router.register(r'completion', AdmissionCompletionViewSet, basename='admission-completion')

urlpatterns = [
    # আবেদনের স্লিপ (আবেদন হলেই) আর পুরো কপি (selected হলে)
    path('slip/<str:application_number>/', AdmissionSlipView.as_view(), name='admission-slip'),
    path('copy/<str:application_number>/', AdmissionCopyView.as_view(), name='admission-copy'),

    # Router for the new Architecture API (/api/admissions/...)
    path('', include(router.urls)),

    # Bulk Custom API
    # path('bulk-import/', BulkImportAPIView.as_view(), name='admission-bulk-import'),
]
