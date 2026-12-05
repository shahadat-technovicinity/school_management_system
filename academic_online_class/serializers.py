from rest_framework import serializers
from .models import FeeType, FeeStructure


class FeeTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = FeeType
        fields = "__all__"


class FeeStructureSerializer(serializers.ModelSerializer):
    class Meta:
        model = FeeStructure
        fields = "__all__"

    def validate(self, data):
        cls, sec = data["academic_class"], data.get("section")
        if data["last_date"] < data["start_date"]:
            raise serializers.ValidationError("last_date must be after start_date")
        if sec and sec.academic_class_id != cls.id:  # Section-এ class FK-র আসল নাম দিন
            raise serializers.ValidationError("Section does not belong to this class")
        if not sec and cls.section_set.exists():  # আসল related name দিন
            raise serializers.ValidationError("This class has sections; please select a section")
        return data