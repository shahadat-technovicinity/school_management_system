from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import models
from django.utils import timezone
from rest_framework import serializers


def compute_status(window, now=None):
    """'open' | 'not_started' | 'closed'। শুধু সার্ভারের ঘড়ি দিয়ে হিসাব।"""
    now = now or timezone.now()
    if window is None or not window.is_active:
        return 'closed'
    if now < window.start_at:
        return 'not_started'
    if now >= window.end_at:
        return 'closed'
    return 'open'


class AdmissionWindow(models.Model):
    """আবেদনের চালু/বন্ধ সময়। সবচেয়ে সর্বশেষ রেকর্ডটাই চালু ধরা হয়।"""

    start_at = models.DateTimeField(help_text="এই সময় থেকে আবেদন চালু (বাংলাদেশ সময়)")
    end_at = models.DateTimeField(help_text="এই সময়ে আবেদন বন্ধ। ২০ তারিখ পুরোটা খোলা রাখতে ২১ তারিখ ০০:০০ দিন")
    is_active = models.BooleanField(default=True, help_text="টিক তুলে দিলে সময় থাকলেও আবেদন বন্ধ")
    closed_message = models.CharField(max_length=255, blank=True, default="আবেদনের সময় শেষ হয়েছে।")
    not_started_message = models.CharField(max_length=255, blank=True, default="আবেদন এখনো শুরু হয়নি।")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-id']
        verbose_name = "Admission Window"
        verbose_name_plural = "Admission Windows"

    def __str__(self):
        return f"{self.start_at:%Y-%m-%d %H:%M} -> {self.end_at:%Y-%m-%d %H:%M}"

    def clean(self):
        if self.start_at and self.end_at and self.end_at <= self.start_at:
            raise DjangoValidationError({'end_at': "শেষের সময় শুরুর সময়ের পরে হতে হবে।"})

    @classmethod
    def current(cls):
        return cls.objects.order_by('-id').first()

    @classmethod
    def message_for(cls, status, window=None):
        if status == 'open':
            return ''
        if window is None:
            return "আবেদন এখন বন্ধ আছে।"
        if not window.is_active:
            return window.closed_message or "আবেদন এখন বন্ধ আছে।"
        return window.not_started_message if status == 'not_started' else window.closed_message

    @classmethod
    def ensure_open(cls):
        """আবেদন জমার view/serializer এ ডাকুন। বন্ধ থাকলে 400 দেয়, আবেদন সেভ হয় না।"""
        window = cls.current()
        status = compute_status(window)
        if status != 'open':
            raise serializers.ValidationError({'detail': cls.message_for(status, window), 'status': status})