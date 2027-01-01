from django.urls import path

from . import views

urlpatterns = [
    path('schedules/', views.ScheduleListCreateView.as_view(), name='admission-result-schedules'),
    path('schedules/<int:pk>/', views.ScheduleDetailView.as_view(), name='admission-result-schedule'),
    path('result/', views.PublicAdmissionResultView.as_view(), name='admission-public-result'),
]
