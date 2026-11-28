from django.db.models import Q
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.core.models import log_action
from .models import Booking
from .serializers import BookingCreateSerializer, BookingSerializer
from .services import create_booking, request_cancellation


class BookingViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = BookingSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        queryset = Booking.objects.select_related("event", "event__venue", "user").prefetch_related("items", "tickets")
        if user.is_superuser:
            return queryset
        if user.is_organizer:
            return queryset.filter(Q(user=user) | Q(event__organizer__user=user)).distinct()
        return queryset.filter(user=user)

    def create(self, request, *args, **kwargs):
        serializer = BookingCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking, _ = create_booking(
            user=request.user,
            items=serializer.validated_data["items"],
            seat_ids=serializer.validated_data.get("seat_ids", []),
            request=request,
        )
        return Response(BookingSerializer(booking, context={"request": request}).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        booking = self.get_object()
        force = bool(
            request.user.is_superuser
            or (request.user.is_organizer and booking.event.organizer.user_id == request.user.id)
        )
        if not force and booking.user_id != request.user.id:
            raise PermissionDenied("You do not own this booking.")
        booking, refund = request_cancellation(
            booking=booking,
            user=request.user,
            reason=request.data.get("reason", ""),
            force=force,
            request=request,
        )
        log_action(
            action="booking.cancelled",
            entity_type="Booking",
            entity_id=booking.reference,
            actor=request.user,
            metadata={"refund_id": refund.provider_refund_id if refund else None},
            request=request,
        )
        return Response({"booking": BookingSerializer(booking).data, "refund_id": refund.id if refund else None})
