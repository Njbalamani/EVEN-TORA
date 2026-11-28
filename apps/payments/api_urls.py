from django.urls import path
from rest_framework.routers import DefaultRouter

from . import api_views

router = DefaultRouter()
router.register("payments", api_views.PaymentViewSet, basename="payment")
router.register("refunds", api_views.RefundViewSet, basename="refund")

urlpatterns = [
    path("payments/webhook/stripe/", api_views.stripe_webhook, name="api-stripe-webhook"),
    path("payments/verify-session/", api_views.VerifyCheckoutSessionAPIView.as_view(), name="api-verify-session"),
] + router.urls
