from django.urls import path
from . import views

urlpatterns = [
    path('due/', views.DueView.as_view(), name='bkash-due'),
    path('inquiry/', views.InquiryView.as_view(), name='bkash-inquiry'),
    path('payment/', views.PaymentView.as_view(), name='bkash-payment'),
    path('tsq/', views.TsqView.as_view(), name='bkash-tsq'),
]