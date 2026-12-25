from django.urls import path

from .views import FormerTeacherDetailView, FormerTeacherListCreateView

urlpatterns = [
    path('former-teachers/', FormerTeacherListCreateView.as_view(), name='former-teacher-list'),
    path('former-teachers/<int:pk>/', FormerTeacherDetailView.as_view(), name='former-teacher-detail'),
]
