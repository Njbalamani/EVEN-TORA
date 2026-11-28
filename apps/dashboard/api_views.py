import csv
import io
from collections import defaultdict
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.bookings.models import Booking, BookingItem
from apps.core.models import Notification, create_notification, log_action
from apps.events.models import Event, Review
from apps.events.serializers import EventListSerializer
from apps.payments.models import Payment
from apps.tickets.models import CheckInRecord, QRCodeTicket


def _organizer_events(user):
    if user.is_superuser:
        return Event.objects.all()
    return Event.objects.filter(organizer__user=user)


def _require_organizer(user):
    if not (user.is_organizer or user.is_superuser):
        raise PermissionDenied("Organizer access is required.")


def _csv_value(value):
    text = "" if value is None else str(value)
    if text.startswith(("=", "+", "-", "@")):
        return "'" + text
    return text


def _event_performance(event):
    confirmed = event.bookings.filter(status=Booking.Status.CONFIRMED)
    revenue = BookingItem.objects.filter(booking__event=event, booking__status=Booking.Status.CONFIRMED).aggregate(
        total=Sum("line_total")
    )["total"] or Decimal("0.00")
    attendance = CheckInRecord.objects.filter(event=event, result="success").count()
    return {
        "id": event.id,
        "title": event.title,
        "slug": event.slug,
        "status": event.status,
        "start_datetime": event.start_datetime,
        "bookings": confirmed.count(),
        "tickets_sold": event.ticket_types.aggregate(total=Sum("sold"))["total"] or 0,
        "revenue": str(revenue),
        "attendance": attendance,
        "available": sum(ticket_type.available for ticket_type in event.ticket_types.all()),
    }


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def organizer_summary(request):
    user = request.user
    _require_organizer(user)
    queryset = _organizer_events(user)
    events = list(queryset.select_related("category", "venue").prefetch_related("ticket_types").order_by("start_datetime"))
    event_ids = [event.id for event in events]
    bookings = Booking.objects.filter(event_id__in=event_ids)
    confirmed = bookings.filter(status=Booking.Status.CONFIRMED)
    revenue = BookingItem.objects.filter(booking__event_id__in=event_ids, booking__status=Booking.Status.CONFIRMED).aggregate(
        total=Sum("line_total")
    )["total"] or Decimal("0.00")
    attendance = CheckInRecord.objects.filter(event_id__in=event_ids, result="success").count()

    monthly = defaultdict(Decimal)
    for item in BookingItem.objects.filter(
        booking__event_id__in=event_ids, booking__status=Booking.Status.CONFIRMED
    ).select_related("booking"):
        key = item.booking.confirmed_at.strftime("%Y-%m") if item.booking.confirmed_at else item.created_at.strftime("%Y-%m")
        monthly[key] += item.line_total

    upcoming = [event for event in events if event.start_datetime >= timezone.now() and event.status == "published"][:6]
    return Response(
        {
            "totals": {
                "events": len(events),
                "bookings": bookings.count(),
                "confirmed_bookings": confirmed.count(),
                "tickets_sold": sum(event.tickets_sold for event in events),
                "revenue": str(revenue),
                "attendance": attendance,
                "check_in_rate": round(attendance / max(sum(event.tickets_sold for event in events), 1) * 100, 1),
            },
            "revenue_by_month": [{"month": key, "value": str(value)} for key, value in sorted(monthly.items())],
            "upcoming_events": EventListSerializer(upcoming, many=True, context={"request": request}).data,
            "event_performance": [_event_performance(event) for event in events],
        }
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def organizer_bookings(request):
    _require_organizer(request.user)
    event_ids = _organizer_events(request.user).values_list("id", flat=True)
    bookings = (
        Booking.objects.filter(event_id__in=event_ids)
        .select_related("event", "event__venue", "user")
        .prefetch_related("tickets")
        .order_by("-created_at")[:100]
    )
    data = []
    for booking in bookings:
        tickets = list(booking.tickets.all())
        data.append(
            {
                "id": booking.id,
                "reference": booking.reference,
                "event_title": booking.event.title,
                "event_slug": booking.event.slug,
                "attendee": booking.user.display_name,
                "attendee_email": booking.user.email,
                "status": booking.status,
                "total": str(booking.total),
                "currency": booking.currency,
                "tickets": len(tickets),
                "checked_in": sum(1 for ticket in tickets if ticket.status == QRCodeTicket.Status.CHECKED_IN),
                "created_at": booking.created_at,
                "can_cancel": booking.status
                in {Booking.Status.PENDING_PAYMENT, Booking.Status.CONFIRMED},
            }
        )
    return Response({"results": data})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def organizer_bookings_export(request):
    _require_organizer(request.user)
    event_ids = _organizer_events(request.user).values_list("id", flat=True)
    bookings = (
        Booking.objects.filter(event_id__in=event_ids)
        .select_related("event", "event__venue", "user")
        .prefetch_related("tickets")
        .order_by("-created_at")
    )
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Reference",
            "Event",
            "Venue",
            "Attendee",
            "Email",
            "Status",
            "Tickets",
            "Checked in",
            "Total",
            "Currency",
            "Created at",
        ]
    )
    for booking in bookings:
        tickets = list(booking.tickets.all())
        writer.writerow(
            [
                _csv_value(booking.reference),
                _csv_value(booking.event.title),
                _csv_value(booking.event.venue.name),
                _csv_value(booking.user.display_name),
                _csv_value(booking.user.email),
                _csv_value(booking.status),
                len(tickets),
                sum(1 for ticket in tickets if ticket.status == QRCodeTicket.Status.CHECKED_IN),
                _csv_value(booking.total),
                _csv_value(booking.currency),
                _csv_value(booking.created_at.isoformat()),
            ]
        )
    log_action(
        action="bookings.exported",
        entity_type="Booking",
        entity_id="bulk",
        actor=request.user,
        request=request,
    )
    response = HttpResponse(output.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="eventora-bookings.csv"'
    response["X-Content-Type-Options"] = "nosniff"
    return response


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def organizer_checkins(request):
    _require_organizer(request.user)
    event_ids = _organizer_events(request.user).values_list("id", flat=True)
    tickets = (
        QRCodeTicket.objects.filter(booking__event_id__in=event_ids)
        .select_related("booking__event", "booking__user", "ticket_type", "seat")
        .order_by("-issued_at")[:100]
    )
    data = [
        {
            "id": ticket.id,
            "token": str(ticket.token),
            "event_title": ticket.booking.event.title,
            "attendee": ticket.booking.user.display_name,
            "ticket_type": ticket.ticket_type.name,
            "seat": str(ticket.seat) if ticket.seat_id else None,
            "status": ticket.status,
            "checked_in_at": ticket.checked_in_at,
            "issued_at": ticket.issued_at,
        }
        for ticket in tickets
    ]
    return Response({"results": data})


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def organizer_reviews(request):
    _require_organizer(request.user)
    queryset = (
        Review.objects.all()
        if request.user.is_superuser
        else Review.objects.filter(event__in=_organizer_events(request.user))
    )
    queryset = queryset.select_related("event", "user").order_by("-created_at")
    if request.method == "GET":
        status_filter = request.query_params.get("status", "pending")
        if status_filter == "pending":
            queryset = queryset.filter(is_approved=False)
        elif status_filter == "approved":
            queryset = queryset.filter(is_approved=True)
        data = [
            {
                "id": review.id,
                "event_title": review.event.title,
                "event_slug": review.event.slug,
                "user_name": review.user.display_name,
                "rating": review.rating,
                "comment": review.comment,
                "is_approved": review.is_approved,
                "created_at": review.created_at,
            }
            for review in queryset[:100]
        ]
        return Response({"results": data})

    approved = request.data.get("approved") in {True, 1, "1", "true", "True"}
    review = get_object_or_404(queryset, id=request.data.get("review_id"))
    review.is_approved = approved
    review.save(update_fields=["is_approved", "updated_at"])
    if approved:
        create_notification(
            user=review.user,
            title="Your review was published",
            message=f"Your review for {review.event.title} is now visible to attendees.",
            notification_type="event",
            event=review.event,
        )
    log_action(
        action="review.approved" if approved else "review.hidden",
        entity_type="Review",
        entity_id=review.id,
        actor=request.user,
        metadata={"event_id": review.event_id},
        request=request,
    )
    return Response({"id": review.id, "is_approved": review.is_approved})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def attendee_summary(request):
    user = request.user
    bookings = Booking.objects.filter(user=user).select_related("event", "event__venue")
    confirmed = bookings.filter(status=Booking.Status.CONFIRMED)
    spend = Payment.objects.filter(booking__user=user, status=Payment.Status.SUCCEEDED).aggregate(total=Sum("amount"))[
        "total"
    ] or Decimal("0.00")
    notifications = Notification.objects.filter(user=user, is_read=False).order_by("-created_at")[:8]
    upcoming = [booking for booking in confirmed if booking.event.start_datetime >= timezone.now()][:6]
    return Response(
        {
            "totals": {
                "bookings": bookings.count(),
                "confirmed": confirmed.count(),
                "tickets": QRCodeTicket.objects.filter(attendee=user).count(),
                "spend": str(spend),
            },
            "upcoming": [
                {
                    "id": booking.id,
                    "reference": booking.reference,
                    "title": booking.event.title,
                    "slug": booking.event.slug,
                    "start_datetime": booking.event.start_datetime,
                    "venue": booking.event.venue.name,
                    "status": booking.status,
                    "can_cancel": (
                        booking.status == Booking.Status.CONFIRMED
                        and (booking.event.start_datetime - timezone.now()).total_seconds() > 24 * 3600
                    ),
                }
                for booking in upcoming
            ],
            "notifications": [
                {"id": item.id, "title": item.title, "message": item.message, "created_at": item.created_at}
                for item in notifications
            ],
        }
    )
