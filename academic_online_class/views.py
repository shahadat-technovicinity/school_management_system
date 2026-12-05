from rest_framework.generics import ListCreateAPIView, RetrieveUpdateDestroyAPIView
from .models import FeeType, FeeStructure
from .serializers import FeeTypeSerializer, FeeStructureSerializer


# ---------- Fee Type (form fillup, semester fee ইত্যাদি) ----------
class FeeTypeListCreate(ListCreateAPIView):
    queryset = FeeType.objects.all().order_by("name")
    serializer_class = FeeTypeSerializer


class FeeTypeDetail(RetrieveUpdateDestroyAPIView):
    queryset = FeeType.objects.all()
    serializer_class = FeeTypeSerializer
    lookup_field = "id"


# ---------- Fee Structure (class/section অনুযায়ী fee) ----------
class FeeStructureListCreate(ListCreateAPIView):
    serializer_class = FeeStructureSerializer

    def get_queryset(self):
        qs = FeeStructure.objects.select_related(
            "fee_type", "academic_class", "section"
        ).order_by("-created_at")

        # optional filter: ?academic_class=1&section=2&fee_type=3
        params = self.request.query_params
        for field in ("academic_class", "section", "fee_type"):
            value = params.get(field)
            if value:
                qs = qs.filter(**{f"{field}_id": value})
        return qs


class FeeStructureDetail(RetrieveUpdateDestroyAPIView):
    queryset = FeeStructure.objects.all()
    serializer_class = FeeStructureSerializer
    lookup_field = "id"