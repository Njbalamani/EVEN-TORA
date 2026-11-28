from rest_framework import serializers

from .models import Payment, Refund


class PaymentSerializer(serializers.ModelSerializer):
    booking_reference = serializers.CharField(source="booking.reference", read_only=True)

    class Meta:
        model = Payment
        fields = [
            "id", "booking_reference", "provider", "provider_order_id", "provider_payment_id",
            "status", "amount", "currency", "checkout_url", "failure_message", "created_at", "updated_at",
        ]
        read_only_fields = fields


class RefundSerializer(serializers.ModelSerializer):
    booking_reference = serializers.CharField(source="booking.reference", read_only=True)

    class Meta:
        model = Refund
        fields = [
            "id", "booking_reference", "provider_refund_id", "amount", "reason",
            "status", "created_at", "updated_at",
        ]
        read_only_fields = fields
