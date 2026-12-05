from django.urls import path
from .views import (
    FeeTypeListCreate, FeeTypeDetail,
    FeeStructureListCreate, FeeStructureDetail,
)

urlpatterns = [
    path("fee-types/", FeeTypeListCreate.as_view(), name="fee-type-list-create"),
    path("fee-types/<int:id>/", FeeTypeDetail.as_view(), name="fee-type-detail"),

    path("fees/", FeeStructureListCreate.as_view(), name="fee-list-create"),
    path("fees/<int:id>/", FeeStructureDetail.as_view(), name="fee-detail"),
]