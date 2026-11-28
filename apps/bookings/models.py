import uuid

from django.db import models
from django.utils import timezone

from apps.core.models import TimeStampedModel


def generate_booking_reference():
    return "EV-" + uuid.uuid4().hex[:10].upper()


class Booking(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING_PAYMENT = "pending_payment", "Pending Payment"
        CONFIRMED = "confirmed", "Confirmed"
        CANCELLED = "cancelled", "Cancelled"
        REFUNDED = "refunded", "Refunded"
        EXPIRED = "expired", "Expired"

    user = models.ForeignKey("accounts.CustomUser", on_delete=models.CASCADE, related_name="bookings")
    event = models.ForeignKey("events.Event", on_delete=models.PROTECT, related_name="bookings")
    reference = models.CharField(max_length=24, unique=True, default=generate_booking_reference, db_index=True)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.PENDING_PAYMENT, db_index=True)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    service_fee = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    currency = models.CharField(max_length=8, default="usd")
    expires_at = models.DateTimeField(null=True, blank=True, db_index=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancellation_reason = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "status"]), models.Index(fields=["event", "status"])]

    def __str__(self):
        return self.reference

    @property
    def is_expired(self):
        return bool(self.expires_at and timezone.now() > self.expires_at and self.status == self.Status.PENDING_PAYMENT)


class BookingItem(TimeStampedModel):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="items")
    ticket_type = models.ForeignKey("events.TicketType", on_delete=models.PROTECT, related_name="booking_items")
    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    line_total = models.DecimalField(max_digits=12, decimal_places=2)
    seats = models.ManyToManyField("events.Seat", blank=True, related_name="booking_items")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["booking", "ticket_type"], name="one_item_per_ticket_type_per_booking")
        ]

    def __str__(self):
        return f"{self.booking.reference}: {self.ticket_type.name} x{self.quantity}"
