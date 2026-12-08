from django.urls import path

from .views import AdmissionStatusView

urlpatterns = [
    path('status/', AdmissionStatusView.as_view(), name='admission-window-status'),
]