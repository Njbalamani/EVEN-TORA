from rest_framework import serializers

from .models import CheckInRecord, QRCodeTicket


class QRCodeTicketSerializer(serializers.ModelSerializer):
    event_title = serializers.CharField(source="booking.event.title", read_only=True)
    event_start = serializers.DateTimeField(source="booking.event.start_datetime", read_only=True)
    venue_name = serializers.CharField(source="booking.event.venue.name", read_only=True)
    booking_reference = serializers.CharField(source="booking.reference", read_only=True)
    ticket_type_name = serializers.CharField(source="ticket_type.name", read_only=True)
    qr_payload = serializers.CharField(source="payload", read_only=True)
    qr_image_url = serializers.SerializerMethodField()
    pdf_url = serializers.SerializerMethodField()
    seat_label = serializers.SerializerMethodField()

    class Meta:
        model = QRCodeTicket
        fields = [
            "id", "token", "event_title", "event_start", "venue_name", "booking_reference",
            "ticket_type", "ticket_type_name", "seat", "seat_label", "status", "qr_payload", "qr_image_url",
            "pdf_url", "issued_at", "checked_in_at",
        ]
        read_only_fields = fields

    def get_qr_image_url(self, obj):
        return obj.qr_image.url if obj.qr_image else None

    def get_pdf_url(self, obj):
        return obj.pdf_file.url if obj.pdf_file else None

    def get_seat_label(self, obj):
        return str(obj.seat) if obj.seat_id else None


class CheckInRecordSerializer(serializers.ModelSerializer):
    ticket = serializers.SerializerMethodField()
    event = serializers.SerializerMethodField()

    class Meta:
        model = CheckInRecord
        fields = ["ticket", "event", "result", "scanned_at"]
        read_only_fields = fields

    def get_ticket(self, obj):
        return str(obj.ticket)

    def get_event(self, obj):
        return obj.event.title


class VerifyTicketSerializer(serializers.Serializer):
    payload = serializers.CharField(help_text="Full QR payload string")
