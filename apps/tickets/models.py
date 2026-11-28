import hashlib
import hmac
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.models import TimeStampedModel


def generate_ticket_token():
    return uuid.uuid4()


class QRCodeTicket(TimeStampedModel):
    class Status(models.TextChoices):
        VALID = "valid", "Valid"
        CHECKED_IN = "checked_in", "Checked In"
        VOID = "void", "Void"

    booking = models.ForeignKey("bookings.Booking", on_delete=models.CASCADE, related_name="tickets")
    booking_item = models.ForeignKey("bookings.BookingItem", on_delete=models.CASCADE, related_name="tickets")
    ticket_type = models.ForeignKey("events.TicketType", on_delete=models.PROTECT, related_name="qr_tickets")
    sequence = models.PositiveIntegerField(default=1)
    seat = models.ForeignKey("events.Seat", null=True, blank=True, on_delete=models.PROTECT, related_name="qr_tickets")
    attendee = models.ForeignKey("accounts.CustomUser", on_delete=models.CASCADE, related_name="tickets")
    token = models.UUIDField(default=generate_ticket_token, unique=True, db_index=True)
    signature = models.CharField(max_length=64, blank=True, db_index=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.VALID, db_index=True)
    qr_image = models.ImageField(upload_to="qr-tickets/", null=True, blank=True)
    pdf_file = models.FileField(upload_to="ticket-pdfs/", null=True, blank=True)
    issued_at = models.DateTimeField(null=True, blank=True)
    checked_in_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["booking", "status"])]
        constraints = [models.UniqueConstraint(fields=["booking_item", "sequence"], name="unique_ticket_sequence")]

    def __str__(self):
        return f"TKT-{str(self.token)[:8].upper()}"

    @property
    def payload(self):
        return f"EVENTORA|{self.id}|{self.token}|{self.signature}"

    def compute_signature(self):
        message = f"{self.id}:{self.token}:{self.booking.reference}:{self.ticket_type_id}"
        return hmac.new(settings.SECRET_KEY.encode(), message.encode(), hashlib.sha256).hexdigest()

    def sign(self):
        self.signature = self.compute_signature()
        return self.signature

    def is_payload_valid(self, payload):
        if not payload or not self.signature:
            return False
        return hmac.compare_digest(payload.strip(), self.payload)

    def mark_checked_in(self):
        self.status = self.Status.CHECKED_IN
        self.checked_in_at = timezone.now()
        self.save(update_fields=["status", "checked_in_at", "updated_at"])


class CheckInRecord(TimeStampedModel):
    class Result(models.TextChoices):
        SUCCESS = "success", "Success"
        DUPLICATE = "duplicate", "Duplicate"
        INVALID = "invalid", "Invalid"

    ticket = models.OneToOneField(QRCodeTicket, on_delete=models.CASCADE, related_name="check_in_record")
    event = models.ForeignKey("events.Event", on_delete=models.CASCADE, related_name="check_in_records")
    scanned_by = models.ForeignKey(
        "accounts.CustomUser", null=True, blank=True, on_delete=models.SET_NULL, related_name="check_ins"
    )
    result = models.CharField(max_length=20, choices=Result.choices, default=Result.SUCCESS, db_index=True)
    note = models.TextField(blank=True)
    scanned_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-scanned_at"]

    def __str__(self):
        return f"{self.ticket} - {self.result}"
