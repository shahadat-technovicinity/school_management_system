"""আবেদনের পাহারাদার: নতুন StudentAdmission সেভ হওয়ার ঠিক আগে সময় দেখে নেয়।

- আবেদনের সময় খোলা না থাকলে নতুন আবেদন সেভ হয় না (DRF এ 400 হয়ে যায়)।
- আগে থেকে থাকা আবেদন edit/update করা যায় (শুধু *নতুন* তৈরি আটকায়)।
- জরুরি দরকারে settings এ ADMISSION_WINDOW_ENFORCE = False দিলে পাহারা বন্ধ।
"""
from django.apps import apps
from django.conf import settings
from django.db.models.signals import pre_save


def _guard(sender, instance, raw=False, **kwargs):
    if raw:                                       # loaddata/fixture
        return
    if not getattr(settings, 'ADMISSION_WINDOW_ENFORCE', True):
        return
    if not instance._state.adding:                # শুধু নতুন তৈরি আটকাব, edit না
        return
    from .models import AdmissionWindow
    AdmissionWindow.ensure_open()


def connect():
    model = apps.get_model('admissions', 'StudentAdmission')
    pre_save.connect(_guard, sender=model, dispatch_uid='admission_window_guard')