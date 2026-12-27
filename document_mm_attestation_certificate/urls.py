from django.urls import path

from .views import AttestationCertificateView

urlpatterns = [
    path('', AttestationCertificateView.as_view(), name='attestation-certificate'),
]
