from django.urls import path

from .views import StipendDetailView, StipendListCreateView

urlpatterns = [
    path('stipends/', StipendListCreateView.as_view(), name='stipend-list'),
    path('stipends/<int:pk>/', StipendDetailView.as_view(), name='stipend-detail'),
]