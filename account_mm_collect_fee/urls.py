from django.urls import path

from .views import (
    CollectFeeView,
    FeeCollectionDetailView,
    FeeCollectionListView,
    StudentFeeSearchView,
)

urlpatterns = [
    path('student-due/', StudentFeeSearchView.as_view(), name='collect-fee-student-due'),
    path('collect/', CollectFeeView.as_view(), name='collect-fee'),
    path('collections/', FeeCollectionListView.as_view(), name='collect-fee-list'),
    path('collections/<int:pk>/', FeeCollectionDetailView.as_view(), name='collect-fee-detail'),
]