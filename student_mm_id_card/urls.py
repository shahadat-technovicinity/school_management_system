from django.urls import path

from .views import StudentIdCardView

urlpatterns = [
    path('', StudentIdCardView.as_view(), name='student-id-card'),
]
