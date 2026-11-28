from rest_framework import serializers

from apps.events.serializers import SeatSerializer, TicketTypeSerializer
from .models import Booking, BookingItem


class BookingItemSerializer(serializers.ModelSerializer):
    ticket_type = TicketTypeSerializer(read_only=True)
    seats = SeatSerializer(many=True, read_only=True)

    class Meta:
        model = BookingItem
        fields = ["id", "ticket_type", "quantity", "unit_price", "line_total", "seats"]


class BookingSerializer(serializers.ModelSerializer):
    event_slug = serializers.CharField(source="event.slug", read_only=True)
    event_title = serializers.CharField(source="event.title", read_only=True)
    event_start = serializers.DateTimeField(source="event.start_datetime", read_only=True)
    venue_name = serializers.CharField(source="event.venue.name", read_only=True)
    user_name = serializers.CharField(source="user.display_name", read_only=True)
    items = BookingItemSerializer(many=True, read_only=True)
    payment_url = serializers.SerializerMethodField()
    ticket_count = serializers.SerializerMethodField()

    class Meta:
        model = Booking
        fields = [
            "id", "reference", "status", "subtotal", "service_fee", "total", "currency",
            "expires_at", "confirmed_at", "cancelled_at", "event", "event_slug", "event_title",
            "event_start", "venue_name", "user_name", "items", "payment_url", "ticket_count", "created_at",
        ]
        read_only_fields = fields

    def get_payment_url(self, obj):
        if hasattr(obj, "payment") and obj.payment.checkout_url:
            return obj.payment.checkout_url
        return None

    def get_ticket_count(self, obj):
        return obj.tickets.count()


class BookingItemCreateSerializer(serializers.Serializer):
    ticket_type_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)


class BookingCreateSerializer(serializers.Serializer):
    items = BookingItemCreateSerializer(many=True)
    seat_ids = serializers.ListField(child=serializers.IntegerField(), required=False, default=list)
