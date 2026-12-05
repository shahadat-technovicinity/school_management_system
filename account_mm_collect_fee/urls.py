from django.urls import path

from .views import (
    CollectFeeView,
    FeeCollectionDetailView,
    FeeCollectionListView,
    StudentFeeSearchView,
)

urlpatterns = [
    path('due/', StudentFeeSearchView.as_view(), name='student-due'),
    path('collect/', CollectFeeView.as_view(), name='collect-fee'),
    path('collections/', FeeCollectionListView.as_view(), name='collection-list'),
    path('collections/<int:pk>/', FeeCollectionDetailView.as_view(), name='collection-detail'),
]