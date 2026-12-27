from django.urls import path

from .views import (
    ApplicationDetailView,
    ApplicationDownloadView,
    ApplicationListCreateView,
    ApplicationStatusView,
    ApplyByIdView,
    AttestationCertificateView,
)

urlpatterns = [
    path('', AttestationCertificateView.as_view(), name='attestation-certificate'),
    path('applications/', ApplicationListCreateView.as_view(), name='attestation-applications'),
    path('applications/by-id/', ApplyByIdView.as_view(), name='attestation-apply-by-id'),
    path('applications/<int:pk>/', ApplicationDetailView.as_view(), name='attestation-application'),
    path('applications/<int:pk>/status/', ApplicationStatusView.as_view(), name='attestation-status'),
    path('applications/<int:pk>/download-pdf/', ApplicationDownloadView.as_view(), name='attestation-download'),
]
