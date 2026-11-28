from django.db import models

from apps.core.models import TimeStampedModel


class Payment(TimeStampedModel):
    class Status(models.TextChoices):
        CREATED = "created", "Created"
        PENDING = "pending", "Pending"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        CANCELED = "canceled", "Canceled"
        REFUNDED = "refunded", "Refunded"

    booking = models.OneToOneField("bookings.Booking", on_delete=models.CASCADE, related_name="payment")
    provider = models.CharField(max_length=30, default="stripe")
    provider_order_id = models.CharField(max_length=180, blank=True, db_index=True)
    provider_payment_id = models.CharField(max_length=180, blank=True, db_index=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.CREATED, db_index=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=8, default="usd")
    checkout_url = models.URLField(blank=True)
    failure_message = models.TextField(blank=True)
    raw_payload = models.JSONField(default=dict, blank=True)

    def __str__(self):
        return f"{self.booking.reference}: {self.status}"


class Refund(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    payment = models.ForeignKey(Payment, on_delete=models.CASCADE, related_name="refunds")
    booking = models.ForeignKey("bookings.Booking", on_delete=models.CASCADE, related_name="refunds")
    provider_refund_id = models.CharField(max_length=180, blank=True, db_index=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    reason = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    processed_by = models.ForeignKey(
        "accounts.CustomUser", null=True, blank=True, on_delete=models.SET_NULL, related_name="processed_refunds"
    )
    raw_payload = models.JSONField(default=dict, blank=True)

    def __str__(self):
        return f"Refund {self.booking.reference} ({self.status})"
