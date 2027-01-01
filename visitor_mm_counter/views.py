import re

from django.db.models import F, Sum
from django.utils import timezone
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import DailyVisitor

_ID = re.compile(r'^[A-Za-z0-9_-]{8,64}$')


def _stats():
    today = timezone.localdate()
    month = DailyVisitor.objects.filter(date__year=today.year, date__month=today.month)
    return {
        'today': DailyVisitor.objects.filter(date=today).count(),
        'this_month': month.count(),
        'total': DailyVisitor.objects.count(),
        'total_page_views': DailyVisitor.objects.aggregate(n=Sum('page_views'))['n'] or 0,
    }


class _PublicView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]


class HitView(_PublicView):
    """ওয়েবসাইট খুললে ফ্রন্ট এন্ড ডাকবে। একই ভিজিটর দিনে একবারই গোনা হয়।"""

    @swagger_auto_schema(request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT, required=['visitor_id'],
        properties={'visitor_id': openapi.Schema(type=openapi.TYPE_STRING, description='ব্রাউজারে রাখা random id')},
    ))
    def post(self, request):
        data = request.data if hasattr(request.data, 'get') else {}
        visitor_id = str(data.get('visitor_id') or '')
        if not _ID.match(visitor_id):
            return Response({'detail': 'visitor_id ৮ থেকে ৬৪ অক্ষরের হতে হবে।'}, status=400)
        row, created = DailyVisitor.objects.get_or_create(date=timezone.localdate(), visitor_id=visitor_id)
        if not created:
            DailyVisitor.objects.filter(pk=row.pk).update(page_views=F('page_views') + 1)
        return Response(_stats())


class StatsView(_PublicView):
    """শুধু সংখ্যা দেখা; কিছু গোনা হয় না।"""

    def get(self, request):
        return Response(_stats())
