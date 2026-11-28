from django.db import transaction
from rest_framework import serializers

from .models import Event, EventCategory, Review, Seat, TicketType, Venue


class EventCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = EventCategory
        fields = ["id", "name", "slug", "icon", "description"]


class VenueSerializer(serializers.ModelSerializer):
    class Meta:
        model = Venue
        fields = ["id", "name", "address", "city", "country", "capacity", "latitude", "longitude"]


class TicketTypeSerializer(serializers.ModelSerializer):
    available = serializers.IntegerField(read_only=True)
    is_on_sale = serializers.BooleanField(read_only=True)

    class Meta:
        model = TicketType
        fields = [
            "id", "name", "description", "price", "quantity", "sold", "available",
            "max_per_order", "is_seated", "sales_start", "sales_end", "is_active", "is_on_sale",
        ]
        read_only_fields = ["sold"]


class TicketTypeWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = TicketType
        fields = [
            "name", "description", "price", "quantity", "max_per_order", "is_seated",
            "sales_start", "sales_end", "is_active",
        ]

    def validate_price(self, value):
        if value < 0:
            raise serializers.ValidationError("Price cannot be negative.")
        return value

    def validate_quantity(self, value):
        if value < 1:
            raise serializers.ValidationError("Quantity must be at least one.")
        return value


class NestedTicketTypeWriteSerializer(TicketTypeWriteSerializer):
    id = serializers.IntegerField(required=False)

    class Meta(TicketTypeWriteSerializer.Meta):
        fields = TicketTypeWriteSerializer.Meta.fields + ["id"]

    def validate_quantity(self, value):
        if self.instance and value < self.instance.sold:
            raise serializers.ValidationError("Quantity cannot be below tickets already sold.")
        return value


class SeatSerializer(serializers.ModelSerializer):
    class Meta:
        model = Seat
        fields = ["id", "section", "row", "number", "status", "ticket_type"]


class EventListSerializer(serializers.ModelSerializer):
    category = EventCategorySerializer(read_only=True)
    venue = VenueSerializer(read_only=True)
    organizer_name = serializers.CharField(source="organizer.organization_name", read_only=True)
    is_sales_open = serializers.BooleanField(read_only=True)
    min_price = serializers.SerializerMethodField()
    ticket_count = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = [
            "id", "title", "slug", "description", "banner", "start_datetime", "end_datetime",
            "category", "venue", "organizer_name", "status", "featured", "tags", "accent_color",
            "is_sales_open", "min_price", "ticket_count",
        ]

    def get_min_price(self, obj):
        prices = list(obj.ticket_types.filter(is_active=True).values_list("price", flat=True))
        return min(prices) if prices else None

    def get_ticket_count(self, obj):
        from django.db.models import Sum

        return obj.ticket_types.filter(is_active=True).aggregate(total=Sum("quantity"))["total"] or 0


class EventDetailSerializer(EventListSerializer):
    ticket_types = TicketTypeSerializer(many=True, read_only=True)
    seat_map = serializers.SerializerMethodField()
    reviews = serializers.SerializerMethodField()

    class Meta(EventListSerializer.Meta):
        fields = EventListSerializer.Meta.fields + ["ticket_types", "seat_map", "reviews", "sales_start", "sales_end"]

    def get_seat_map(self, obj):
        if not obj.is_seating_enabled:
            return []
        seats = obj.seats.filter(status__in=[Seat.Status.AVAILABLE, Seat.Status.SOLD, Seat.Status.RESERVED])
        grouped = {}
        for seat in seats:
            key = f"{seat.section}|{seat.row}|{seat.ticket_type_id}"
            grouped.setdefault(key, {"section": seat.section, "row": seat.row, "ticket_type_id": seat.ticket_type_id, "seats": []})
            grouped[key]["seats"].append(SeatSerializer(seat).data)
        return list(grouped.values())

    def get_reviews(self, obj):
        return ReviewSerializer(obj.reviews.filter(is_approved=True)[:10], many=True).data


class EventWriteSerializer(serializers.ModelSerializer):
    ticket_types = NestedTicketTypeWriteSerializer(many=True)

    class Meta:
        model = Event
        fields = [
            "title", "description", "banner", "category", "venue", "start_datetime", "end_datetime",
            "sales_start", "sales_end", "tags", "featured", "is_seating_enabled", "accent_color", "ticket_types",
        ]

    def validate(self, attrs):
        start = attrs.get("start_datetime", getattr(self.instance, "start_datetime", None))
        end = attrs.get("end_datetime", getattr(self.instance, "end_datetime", None))
        if start and end and end <= start:
            raise serializers.ValidationError({"end_datetime": "End must be after start."})
        sales_start = attrs.get("sales_start", getattr(self.instance, "sales_start", None))
        sales_end = attrs.get("sales_end", getattr(self.instance, "sales_end", None))
        if sales_start and sales_end and sales_end <= sales_start:
            raise serializers.ValidationError({"sales_end": "Sales end must be after sales start."})
        if "ticket_types" in attrs and not attrs["ticket_types"]:
            raise serializers.ValidationError({"ticket_types": "At least one ticket type is required."})
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        ticket_types_data = validated_data.pop("ticket_types")
        user = self.context["request"].user
        organizer = getattr(user, "organizer_profile", None)
        if organizer is None and user.is_superuser:
            from apps.accounts.models import OrganizerProfile

            organizer, _ = OrganizerProfile.objects.get_or_create(
                user=user, defaults={"organization_name": "Eventora Administration"}
            )
        if organizer is None:
            raise serializers.ValidationError({"organizer": "Only organizer accounts can create events."})
        event = Event.objects.create(organizer=organizer, status=Event.Status.DRAFT, **validated_data)
        for ticket_data in ticket_types_data:
            ticket_data.pop("id", None)
            TicketType.objects.create(event=event, **ticket_data)
        return event

    @transaction.atomic
    def update(self, instance, validated_data):
        ticket_types_data = validated_data.pop("ticket_types", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()
        if ticket_types_data is not None:
            for ticket_data in ticket_types_data:
                ticket_id = ticket_data.pop("id", None)
                if ticket_id is None:
                    TicketType.objects.create(event=instance, **ticket_data)
                    continue
                ticket = TicketType.objects.filter(id=ticket_id, event=instance).first()
                if ticket is None:
                    raise serializers.ValidationError({"ticket_types": "Ticket type does not belong to this event."})
                if ticket_data.get("quantity", ticket.quantity) < ticket.sold:
                    raise serializers.ValidationError(
                        {"ticket_types": "Quantity cannot be below tickets already sold."}
                    )
                for field, value in ticket_data.items():
                    setattr(ticket, field, value)
                ticket.save()
        return instance


class BulkSeatSerializer(serializers.Serializer):
    layout = serializers.ListField(child=serializers.DictField())

    @transaction.atomic
    def create(self, validated_data):
        event = self.context["event"]
        if not event.is_seating_enabled:
            raise serializers.ValidationError({"layout": "Seating is not enabled for this event."})
        created = 0
        for block in validated_data["layout"]:
            ticket_type = TicketType.objects.filter(event=event, id=block.get("ticket_type_id"), is_seated=True).first()
            if not ticket_type:
                raise serializers.ValidationError({"layout": "Each block needs a valid seated ticket type ID."})
            section = block.get("section") or "Main"
            for row_data in block.get("rows", []):
                row = str(row_data.get("row") or "").strip()
                count = int(row_data.get("seats") or 0)
                if not row or count < 1:
                    raise serializers.ValidationError({"layout": "Each row needs a row name and seat count."})
                start = int(row_data.get("start_number") or 1)
                seats = [
                    Seat(
                        event=event,
                        ticket_type=ticket_type,
                        section=section,
                        row=row,
                        number=str(start + index),
                    )
                    for index in range(count)
                ]
                Seat.objects.bulk_create(seats, ignore_conflicts=True)
                created += len(seats)
        return {"created": created}


class ReviewSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source="user.display_name", read_only=True)

    class Meta:
        model = Review
        fields = ["id", "rating", "comment", "user_name", "created_at", "is_approved"]
        read_only_fields = ["user_name", "is_approved"]

    def validate_rating(self, value):
        if not 1 <= value <= 5:
            raise serializers.ValidationError("Rating must be between 1 and 5.")
        return value
