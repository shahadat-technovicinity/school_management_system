from django.urls import path

from . import views

urlpatterns = [
    path('hit/', views.HitView.as_view(), name='visitor-hit'),
    path('stats/', views.StatsView.as_view(), name='visitor-stats'),
]
