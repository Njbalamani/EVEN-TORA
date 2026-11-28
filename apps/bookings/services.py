from collections import defaultdict
from datetime import timedelta
from decimal import Decimal
from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.core.models import create_notification, log_action
from apps.events.models import Event, Seat, SeatReservation, TicketType
from apps.bookings.models import Booking, BookingItem
from apps.payments.models import Payment


class PaymentGatewayError(ValidationError):
    pass


def _clean_items(items):
    grouped = defaultdict(int)
    for item in items:
        ticket_type_id = int(item.get("ticket_type_id") or item.get("ticket_type") or 0)
        quantity = int(item.get("quantity") or 0)
        if ticket_type_id and quantity > 0:
            grouped[ticket_type_id] += quantity
    if not grouped:
        raise ValidationError({"items": "At least one valid ticket type and quantity is required."})
    return dict(grouped)


@transaction.atomic
def expire_stale_bookings():
    now = timezone.now()
    bookings = Booking.objects.select_for_update().filter(status=Booking.Status.PENDING_PAYMENT, expires_at__lte=now)
    count = 0
    for booking in bookings:
        payment = Payment.objects.filter(booking=booking).first()
        if payment and payment.status == Payment.Status.SUCCEEDED:
            continue
        cancel_booking(booking, reason="Reservation expired before payment.", release_inventory=True, status=Booking.Status.EXPIRED)
        if payment:
            payment.status = Payment.Status.CANCELED
            payment.failure_message = "Checkout session expired."
            payment.save(update_fields=["status", "failure_message", "updated_at"])
        count += 1
    return count


@transaction.atomic
def create_booking(*, user, items, seat_ids=None, request=None):
    expire_stale_bookings()
    grouped_items = _clean_items(items)
    ticket_type_ids = list(grouped_items.keys())
    ticket_types = {
        ticket_type.id: ticket_type
        for ticket_type in TicketType.objects.select_for_update().filter(id__in=ticket_type_ids)
    }
    event_ids = {ticket_type.event_id for ticket_type in ticket_types.values()}
    if len(event_ids) != 1:
        raise ValidationError({"items": "All ticket types must belong to one event."})
    event = Event.objects.select_for_update().get(id=event_ids.pop())
    if not event.is_sales_open:
        raise ValidationError({"event": "Ticket sales are not open for this event."})

    seat_ids_by_type = defaultdict(list)
    for seat_id in seat_ids or []:
        seat_ids_by_type[int(seat_id)].append(seat_id)

    prepared = []
    subtotal = Decimal("0.00")
    for ticket_type_id, quantity in grouped_items.items():
        ticket_type = ticket_types.get(ticket_type_id)
        if not ticket_type or not ticket_type.is_on_sale:
            raise ValidationError({"items": f"Ticket type {ticket_type_id} is unavailable."})
        if quantity > ticket_type.max_per_order:
            raise ValidationError({"items": f"Maximum {ticket_type.max_per_order} tickets per order for {ticket_type.name}."})
        if quantity > ticket_type.available:
            raise ValidationError({"items": f"Only {ticket_type.available} {ticket_type.name} ticket(s) remain."})
        selected = []
        if ticket_type.is_seated:
            selected = seat_ids_by_type.get(ticket_type_id, [])
            if len(selected) != quantity or len(set(map(str, selected))) != quantity:
                raise ValidationError({"seats": f"Select exactly {quantity} available seats for {ticket_type.name}."})
        prepared.append((ticket_type, quantity, selected))
        subtotal += ticket_type.price * quantity

    service_fee = (subtotal * Decimal(str(settings.SERVICE_FEE_PERCENT)) / Decimal("100")).quantize(Decimal("0.01"))
    total = subtotal + service_fee
    expires_at = timezone.now() + timedelta(minutes=settings.RESERVATION_MINUTES)
    booking = Booking.objects.create(
        user=user,
        event=event,
        subtotal=subtotal,
        service_fee=service_fee,
        total=total,
        currency=settings.PAYMENT_CURRENCY,
        expires_at=expires_at,
    )

    for ticket_type, quantity, selected_seats in prepared:
        item = BookingItem.objects.create(
            booking=booking,
            ticket_type=ticket_type,
            quantity=quantity,
            unit_price=ticket_type.price,
            line_total=ticket_type.price * quantity,
        )
        if selected_seats:
            seats = list(
                Seat.objects.select_for_update().filter(
                    id__in=selected_seats,
                    event=event,
                    ticket_type=ticket_type,
                    status=Seat.Status.AVAILABLE,
                )
            )
            if len(seats) != quantity:
                raise ValidationError({"seats": "One or more selected seats are no longer available."})
            try:
                for seat in seats:
                    SeatReservation.objects.create(
                        seat=seat,
                        user=user,
                        booking=booking,
                        expires_at=expires_at,
                    )
            except IntegrityError as exc:
                raise ValidationError({"seats": "A selected seat was reserved by another attendee."}) from exc
            Seat.objects.filter(id__in=[seat.id for seat in seats], status=Seat.Status.AVAILABLE).update(
                status=Seat.Status.RESERVED
            )
            item.seats.set(seats)
        updated = TicketType.objects.filter(id=ticket_type.id, sold__lte=ticket_type.quantity - quantity).update(
            sold=F("sold") + quantity
        )
        if not updated:
            raise ValidationError({"items": f"{ticket_type.name} sold out while processing your order."})

    payment = Payment.objects.create(
        booking=booking,
        amount=total,
        currency=booking.currency,
        status=Payment.Status.CREATED,
    )
    from apps.payments.services import StripeGateway

    try:
        session = StripeGateway.create_checkout_session(payment)
    except Exception as exc:
        raise PaymentGatewayError({"payment": str(exc)}) from exc
    payment.provider_order_id = session.id
    payment.checkout_url = session.url or ""
    payment.status = Payment.Status.PENDING
    payment.save(update_fields=["provider_order_id", "checkout_url", "status", "updated_at"])

    create_notification(
        user=user,
        title="Reservation created",
        message=f"Your reservation {booking.reference} is held for {settings.RESERVATION_MINUTES} minutes. Complete payment to confirm.",
        notification_type="booking",
        event=event,
        booking=booking,
    )
    log_action(
        action="booking.created",
        entity_type="Booking",
        entity_id=booking.reference,
        actor=user,
        metadata={"total": str(total), "event": event.title},
        request=request,
    )
    return booking, payment


@transaction.atomic
def confirm_booking(booking, *, payment_data=None, request=None):
    booking = Booking.objects.select_for_update().select_related("event", "user").get(pk=booking.pk)
    payment = Payment.objects.select_for_update().get(booking=booking)
    if booking.status == Booking.Status.CONFIRMED:
        return booking
    if booking.status != Booking.Status.PENDING_PAYMENT:
        raise ValidationError({"booking": f"Booking is {booking.status} and cannot be confirmed."})

    booking.status = Booking.Status.CONFIRMED
    booking.confirmed_at = timezone.now()
    booking.save(update_fields=["status", "confirmed_at", "updated_at"])
    payment.status = Payment.Status.SUCCEEDED
    if payment_data:
        payment.provider_payment_id = payment_data.get("payment_intent", payment.provider_payment_id) or ""
        payment.raw_payload = payment_data
    payment.save(update_fields=["status", "provider_payment_id", "raw_payload", "updated_at"])

    SeatReservation.objects.filter(booking=booking, status=SeatReservation.Status.ACTIVE).update(
        status=SeatReservation.Status.CONSUMED
    )
    seat_ids = list(Seat.objects.filter(booking_items__booking=booking).values_list("id", flat=True).distinct())
    Seat.objects.filter(id__in=seat_ids, status=Seat.Status.RESERVED).update(status=Seat.Status.SOLD)

    from apps.tickets.services import issue_tickets
    from apps.core.tasks import booking_email, payment_receipt_email, ticket_email

    tickets = issue_tickets(booking)
    create_notification(
        user=booking.user,
        title="Booking confirmed",
        message=f"Payment received. {len(tickets)} ticket(s) are available in your dashboard.",
        notification_type="payment",
        event=booking.event,
        booking=booking,
    )
    log_action(
        action="booking.confirmed",
        entity_type="Booking",
        entity_id=booking.reference,
        actor=booking.user,
        metadata={"payment": payment.provider_payment_id},
        request=request,
    )
    booking_email.delay(
        booking.user.email,
        booking.reference,
        booking.event.title,
        str(booking.total),
        booking.currency,
        payment_id=payment.id,
    )
    payment_receipt_email.delay(
        booking.user.email,
        booking.reference,
        str(booking.total),
        booking.currency,
        payment_id=payment.id,
    )
    ticket_email.delay(
        booking.user.email,
        booking.reference,
        len(tickets),
        settings.SITE_URL,
        ticket_ids=[ticket.id for ticket in tickets],
    )
    return booking


@transaction.atomic
def cancel_booking(booking, *, reason="", release_inventory=True, status=Booking.Status.CANCELLED, request=None):
    booking = Booking.objects.select_for_update().select_related("event", "user").get(pk=booking.pk)
    if booking.status in {Booking.Status.CANCELLED, Booking.Status.REFUNDED, Booking.Status.EXPIRED}:
        return booking
    booking.status = status
    booking.cancelled_at = timezone.now()
    booking.cancellation_reason = reason
    booking.save(update_fields=["status", "cancelled_at", "cancellation_reason", "updated_at"])

    if release_inventory:
        for item in booking.items.select_related("ticket_type"):
            TicketType.objects.filter(id=item.ticket_type_id, sold__gte=item.quantity).update(
                sold=F("sold") - item.quantity
            )
        SeatReservation.objects.filter(booking=booking, status=SeatReservation.Status.ACTIVE).update(
            status=SeatReservation.Status.RELEASED
        )
        Seat.objects.filter(booking_items__booking=booking, status__in=[Seat.Status.RESERVED, Seat.Status.SOLD]).update(
            status=Seat.Status.AVAILABLE
        )
    return booking


@transaction.atomic
def request_cancellation(*, booking, user, reason="", force=False, request=None):
    if not force and booking.user_id != user.id:
        raise ValidationError({"booking": "You do not own this booking."})
    hours_before_event = (booking.event.start_datetime - timezone.now()).total_seconds() / 3600
    if not force and hours_before_event < 24:
        raise ValidationError({"booking": "Cancellation is only available up to 24 hours before the event."})

    if booking.status == Booking.Status.PENDING_PAYMENT:
        booking = cancel_booking(booking, reason=reason or "Cancelled by attendee.", request=request)
        payment = Payment.objects.get(booking=booking)
        payment.status = Payment.Status.CANCELED
        payment.save(update_fields=["status", "updated_at"])
        return booking, None

    if booking.status != Booking.Status.CONFIRMED:
        raise ValidationError({"booking": "This booking cannot be cancelled."})

    from apps.payments.services import StripeGateway

    payment = Payment.objects.select_for_update().get(booking=booking)
    try:
        refund = StripeGateway.create_refund(payment, reason=reason)
    except Exception as exc:
        raise PaymentGatewayError({"refund": str(exc)}) from exc
    booking = cancel_booking(booking, reason=reason or "Refund requested.", request=request)
    create_notification(
        user=booking.user,
        title="Refund requested",
        message=f"Refund for {booking.reference} is being processed.",
        notification_type="payment",
        event=booking.event,
        booking=booking,
    )
    log_action(
        action="refund.requested",
        entity_type="Booking",
        entity_id=booking.reference,
        actor=user,
        metadata={"amount": str(refund.amount), "provider_refund_id": refund.provider_refund_id},
        request=request,
    )
    return booking, refund
