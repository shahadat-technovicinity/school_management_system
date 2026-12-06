from django.utils import timezone
from rest_framework import serializers

from .models import FeeCollection, FeeCollectionItem


class FeeCollectionItemSerializer(serializers.ModelSerializer):
    fee_name = serializers.SerializerMethodField()

    class Meta:
        model = FeeCollectionItem
        fields = ['id', 'structure_item', 'fee_name', 'fee_amount', 'stipend_percent', 'discount_amount', 'amount']

    def get_fee_name(self, obj):
        head, top = obj.structure_item.fee_head, obj.structure_item.structure.fee_head
        return head.name if head.id == top.id else f"{top.name} > {head.name}"


class FeeCollectionSerializer(serializers.ModelSerializer):
    student_name = serializers.SerializerMethodField()
    admission_number = serializers.SerializerMethodField()   # ছাত্র হলে admission_number, আবেদনকারী হলে application_number
    payer_type = serializers.SerializerMethodField()         # 'student' বা 'admission'
    payment_method_display = serializers.CharField(source='get_payment_method_display', read_only=True)
    items = FeeCollectionItemSerializer(many=True, read_only=True)

    class Meta:
        model = FeeCollection
        fields = [
            'id', 'student', 'admission', 'payer_type', 'student_name', 'admission_number',
            'total_amount', 'discount_amount', 'final_amount',
            'payment_method', 'payment_method_display', 'transaction_id',
            'payment_date', 'status', 'notes', 'items', 'created_at',
        ]
        read_only_fields = fields
        ref_name = 'FeeCollectionMain'

    def get_payer_type(self, obj):
        return 'student' if obj.student_id else 'admission'

    def get_student_name(self, obj):
        if obj.student_id:
            return getattr(obj.student, 'full_name', str(obj.student))
        return obj.admission.student_name_english

    def get_admission_number(self, obj):
        if obj.student_id:
            return obj.student.admission_number
        return obj.admission.application_number


class CollectFeeSerializer(serializers.Serializer):
    student = serializers.IntegerField()
    items = serializers.ListField(
        child=serializers.IntegerField(), allow_empty=False,
        help_text="due list এর item_id গুলো, যেগুলোর টাকা নিচ্ছেন",
    )
    payment_method = serializers.ChoiceField(choices=FeeCollection.PAYMENT_METHOD_CHOICES)
    transaction_id = serializers.CharField(required=False, allow_blank=True, max_length=100)
    payment_date = serializers.DateField(required=False)
    notes = serializers.CharField(required=False, allow_blank=True)

    def validate_items(self, value):
        if len(value) != len(set(value)):
            raise serializers.ValidationError("একই fee দুবার দেওয়া হয়েছে।")
        return value

    def validate(self, attrs):
        method = attrs['payment_method']
        trx = (attrs.get('transaction_id') or '').strip()
        if method != 'cash' and not trx:
            raise serializers.ValidationError({'transaction_id': "Cash ছাড়া অন্য মাধ্যমে transaction ID দিতে হবে।"})
        if trx and FeeCollection.objects.filter(transaction_id=trx).exists():
            raise serializers.ValidationError({'transaction_id': "এই transaction ID আগেই ব্যবহার হয়েছে।"})
        attrs['transaction_id'] = trx or None
        pay_date = attrs.get('payment_date') or timezone.localdate()
        if pay_date > timezone.localdate():
            raise serializers.ValidationError({'payment_date': "ভবিষ্যতের তারিখ দেওয়া যাবে না।"})
        attrs['payment_date'] = pay_date
        return attrs
