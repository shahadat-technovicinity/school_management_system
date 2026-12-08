from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import AdmissionStatusView, AdmissionWindowViewSet

router = DefaultRouter()
router.register(r'windows', AdmissionWindowViewSet, basename='admission-window')

urlpatterns = [
    path('status/', AdmissionStatusView.as_view(), name='admission-window-status'),
    path('', include(router.urls)),
]