import calendar
from datetime import date, timedelta

from django.db.models import Q
from rest_framework import serializers

from accounts_mm_fee_type.models import FeeHead
from .models import Stipend


def add_months(d, n):
    m = d.month - 1 + n
    y, m = d.year + m // 12, m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


class StipendSerializer(serializers.ModelSerializer):
    fee_heads = serializers.PrimaryKeyRelatedField(
        many=True, queryset=FeeHead.objects.all(), required=False,
    )
    duration_months = serializers.IntegerField(
        required=False, write_only=True, min_value=1,
        help_text="fixed হলে কত মাস। দিলে end_date নিজে বের হবে",
    )
    student_name = serializers.SerializerMethodField()
    student_class = serializers.SerializerMethodField()
    student_section = serializers.SerializerMethodField()
    fee_head_names = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()

    class Meta:
        model = Stipend
        fields = [
            'id', 'student', 'student_name', 'student_class', 'student_section',
            'stipend_type_name',
            'apply_to_all', 'fee_heads', 'fee_head_names',
            'percentage', 'reason',
            'duration_type', 'duration_months', 'start_date', 'end_date',
            'status', 'is_active', 'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']
        ref_name = 'Stipend'

    # ---------- read ----------
    def get_student_name(self, obj):
        return getattr(obj.student, 'full_name', str(obj.student))

    def get_student_class(self, obj):
        c = getattr(obj.student, 'class_name_static', None)
        return c.name if c else ''

    def get_student_section(self, obj):
        s = getattr(obj.student, 'section_static', None)
        return s.name if s else ''


    def get_fee_head_names(self, obj):
        return ['সব fee'] if obj.apply_to_all else [h.name for h in obj.fee_heads.all()]

    def get_status(self, obj):
        today = date.today()
        if not obj.is_active:
            return 'inactive'
        if obj.start_date > today:
            return 'upcoming'
        if obj.end_date and obj.end_date < today:
            return 'expired'
        return 'running'

    # ---------- validation ----------
    def validate_stipend_type_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Stipend type এর নাম লিখতে হবে।")
        return value

    def validate_fee_heads(self, heads):
        for h in heads:
            if h.parent_id is not None:
                raise serializers.ValidationError(f"'{h.name}' একটি sub fee। শুধু সর্বোচ্চ স্তরের fee বাছো।")
            if not h.is_active:
                raise serializers.ValidationError(f"'{h.name}' বন্ধ আছে।")
        return heads

    def validate(self, attrs):
        inst = self.instance

        def val(key):
            if key in attrs:
                return attrs[key]
            if inst is None:
                return None
            if key == 'fee_heads':
                return list(inst.fee_heads.all())
            return getattr(inst, key)

        student = val('student')
        apply_to_all = bool(val('apply_to_all'))
        heads = val('fee_heads') or []
        dtype = val('duration_type') or 'lifetime'
        start = val('start_date')
        end = val('end_date')
        months = attrs.pop('duration_months', None)

        # --- কোন fee ---
        if apply_to_all:
            attrs['fee_heads'] = []
            heads = []
        elif not heads:
            raise serializers.ValidationError({'fee_heads': "কমপক্ষে একটা fee বাছো, অথবা সব fee বাছো।"})

        # --- মেয়াদ ---
        if dtype == 'lifetime':
            if months or attrs.get('end_date'):
                raise serializers.ValidationError(
                    {'duration_type': "আজীবন stipend এ শেষ তারিখ বা মাস দেওয়া যাবে না।"}
                )
            attrs['end_date'] = None
            end = None
        else:
            if months:
                end = add_months(start, months) - timedelta(days=1)
                attrs['end_date'] = end
            if not end:
                raise serializers.ValidationError({'end_date': "শেষ তারিখ অথবা কত মাস, একটা দিতে হবে।"})
            if end < start:
                raise serializers.ValidationError({'end_date': "শেষ তারিখ শুরুর তারিখের আগে হতে পারে না।"})

        # --- একই ছাত্রের একই fee তে একই সময়ে দুটো না ---
        base = Stipend.objects.filter(student=student, is_active=True)
        if inst:
            base = base.exclude(pk=inst.pk)
        period = Q(end_date__isnull=True) | Q(end_date__gte=start)
        if end:
            period &= Q(start_date__lte=end)
        base = base.filter(period)

        if apply_to_all:
            clash = base.exists()
        else:
            clash = base.filter(
                Q(apply_to_all=True) | Q(fee_heads__id__in=[h.id for h in heads])
            ).distinct().exists()
        if clash:
            raise serializers.ValidationError(
                "এই ছাত্রের এই সময়ে এই fee এর জন্য আগে থেকেই stipend আছে।"
            )
        return attrs