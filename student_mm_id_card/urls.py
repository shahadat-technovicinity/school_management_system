from django.urls import path

from .views import StudentIdCardView, StudentVerifyView

urlpatterns = [
    path('', StudentIdCardView.as_view(), name='student-id-card'),
    path('verify/<int:student_id>-<str:signature>/', StudentVerifyView.as_view(), name='student-verify'),
]
