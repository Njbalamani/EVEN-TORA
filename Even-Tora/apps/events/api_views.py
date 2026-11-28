from datetime import datetime

from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from rest_framework.schemas.openapi import AutoSchema

from apps.core.models import log_action
from .calendar import build_event_ics
from .models import Event, EventCategory, Review, Seat, TicketType, Venue
from .serializers import (
    BulkSeatSerializer,
    EventCategorySerializer,
    EventDetailSerializer,
    EventListSerializer,
    EventWriteSerializer,
    ReviewSerializer,
    SeatSerializer,
    TicketTypeSerializer,
    TicketTypeWriteSerializer,
    VenueSerializer,
)


def _parse_datetime(value, field_name):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if timezone.is_naive(parsed):
            parsed = timezone.make_aware(parsed)
        return parsed
    except ValueError as exc:
        raise ValidationError({field_name: "Use an ISO 8601 date or datetime."}) from exc


class EventCategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = EventCategory.objects.all()
    serializer_class = EventCategorySerializer
    permission_classes = [AllowAny]


class VenueViewSet(viewsets.ModelViewSet):
    queryset = Venue.objects.order_by("city", "name")
    serializer_class = VenueSerializer

    def get_permissions(self):
        if self.action in {"list", "retrieve"}:
            return [AllowAny()]
        return [IsAuthenticated()]

    def get_queryset(self):
        queryset = Venue.objects.order_by("city", "name")
        if self.action not in {"list", "retrieve"} and not self.request.user.is_staff:
            return queryset.filter(events__organizer__user=self.request.user).distinct()
        return queryset

    def perform_create(self, serializer):
        serializer.save()


class EventAutoSchema(AutoSchema):
    def get_operation_id_base(self, path, method, action):
        if action == "reviews":
            return f"{method.lower()}EventReviews"
        return super().get_operation_id_base(path, method, action)


class EventViewSet(viewsets.ModelViewSet):
    serializer_class = EventDetailSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    schema = EventAutoSchema()

    def get_queryset(self):
        queryset = Event.objects.select_related("category", "venue", "organizer").prefetch_related("ticket_types")
        user = self.request.user
        if self.action in {"list", "retrieve", "reviews", "seats_available", "calendar"}:
            if self.request.query_params.get("mine") == "true" and user.is_authenticated:
                if user.is_superuser:
                    return queryset
                return queryset.filter(organizer__user=user)
            if self.action == "retrieve" and user.is_authenticated and (user.is_superuser or user.is_organizer):
                return queryset.filter(Q(status=Event.Status.PUBLISHED) | Q(organizer__user=user)).distinct()
            return queryset.filter(status=Event.Status.PUBLISHED)
        if not user.is_authenticated:
            return queryset.none()
        if user.is_superuser:
            return queryset
        return queryset.filter(organizer__user=user)

    def get_serializer_class(self):
        if self.action == "list":
            return EventListSerializer
        if self.action in {"create", "update", "partial_update"}:
            return EventWriteSerializer
        return EventDetailSerializer

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        params = request.query_params
        query = params.get("q")
        if query:
            queryset = queryset.filter(
                Q(title__icontains=query)
                | Q(description__icontains=query)
                | Q(tags__icontains=query)
                | Q(venue__city__icontains=query)
            )
        category = params.get("category")
        if category:
            queryset = queryset.filter(Q(category__slug=category) | Q(category_id=category))
        location = params.get("location")
        if location:
            queryset = queryset.filter(
                Q(venue__city__icontains=location)
                | Q(venue__country__icontains=location)
                | Q(venue__name__icontains=location)
            )
        date_from = _parse_datetime(params.get("date_from"), "date_from")
        date_to = _parse_datetime(params.get("date_to"), "date_to")
        if date_from:
            queryset = queryset.filter(start_datetime__gte=date_from)
        if date_to:
            queryset = queryset.filter(start_datetime__lte=date_to)
        if params.get("featured", "").lower() in {"1", "true", "yes"}:
            queryset = queryset.filter(featured=True)
        if params.get("upcoming", "").lower() in {"1", "true", "yes"}:
            queryset = queryset.filter(start_datetime__gte=timezone.now())
        ordering = params.get("ordering", "start_datetime")
        if ordering == "popularity":
            from django.db.models import Count

            queryset = queryset.annotate(bookings=Count("bookings")).order_by("-bookings")
        else:
            queryset = queryset.order_by("start_datetime")
        page = self.paginate_queryset(queryset)
        serializer = EventListSerializer(page, many=True, context={"request": request})
        return self.get_paginated_response(serializer.data)

    def perform_create(self, serializer):
        event = serializer.save()
        log_action(
            action="event.created",
            entity_type="Event",
            entity_id=event.id,
            actor=self.request.user,
            metadata={"title": event.title},
            request=self.request,
        )

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])
    def publish(self, request, pk=None):
        event = self.get_object()
        event.status = Event.Status.PUBLISHED
        event.save(update_fields=["status", "updated_at"])
        log_action(action="event.published", entity_type="Event", entity_id=event.id, actor=request.user, request=request)
        return Response(EventDetailSerializer(event, context={"request": request}).data)

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])
    def unpublish(self, request, pk=None):
        event = self.get_object()
        event.status = Event.Status.UNPUBLISHED
        event.save(update_fields=["status", "updated_at"])
        log_action(action="event.unpublished", entity_type="Event", entity_id=event.id, actor=request.user, request=request)
        return Response(EventDetailSerializer(event, context={"request": request}).data)

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])
    def seats(self, request, pk=None):
        event = self.get_object()
        if not (request.user.is_superuser or event.organizer.user_id == request.user.id):
            raise PermissionDenied("Only the event organizer can manage seats.")
        serializer = BulkSeatSerializer(data=request.data, context={"event": event})
        serializer.is_valid(raise_exception=True)
        return Response(serializer.save(), status=201)

    @action(detail=True, methods=["get", "post"], permission_classes=[IsAuthenticatedOrReadOnly])
    def reviews(self, request, pk=None):
        event = self.get_object()
        if request.method == "GET":
            reviews = event.reviews.filter(is_approved=True)
            return Response(ReviewSerializer(reviews, many=True).data)
        if not event.bookings.filter(user=request.user, status="confirmed").exists():
            raise PermissionDenied("Only attendees with a confirmed booking can review this event.")
        serializer = ReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = serializer.save(event=event, user=request.user)
        return Response(ReviewSerializer(review).data, status=201)

    @action(detail=True, methods=["get"], permission_classes=[AllowAny])
    def calendar(self, request, pk=None):
        event = self.get_object()
        response = HttpResponse(build_event_ics(event), content_type="text/calendar; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="event-{event.slug}.ics"'
        return response

    @action(detail=True, methods=["get"], permission_classes=[AllowAny])
    def seats_available(self, request, pk=None):
        event = self.get_object()
        seats = event.seats.filter(status=Seat.Status.AVAILABLE)
        return Response(SeatSerializer(seats, many=True).data)


class TicketTypeViewSet(viewsets.ModelViewSet):
    serializer_class = TicketTypeSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        queryset = TicketType.objects.select_related("event")
        if self.action in {"list", "retrieve"}:
            return queryset.filter(is_active=True, event__status=Event.Status.PUBLISHED)
        user = self.request.user
        if not user.is_authenticated:
            return queryset.none()
        if user.is_superuser:
            return queryset
        return queryset.filter(event__organizer__user=user)

    def get_serializer_class(self):
        if self.action in {"create", "update", "partial_update"}:
            return TicketTypeWriteSerializer
        return TicketTypeSerializer

    def perform_create(self, serializer):
        event_id = self.request.data.get("event")
        if not event_id:
            raise ValidationError({"event": "Event ID is required."})
        queryset = Event.objects.all() if self.request.user.is_superuser else Event.objects.filter(organizer__user=self.request.user)
        event = queryset.filter(id=event_id).first()
        if not event:
            raise PermissionDenied("You cannot add ticket types to this event.")
        serializer.save(event=event)
