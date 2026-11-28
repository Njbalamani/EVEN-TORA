from datetime import timedelta
from unittest.mock import patch

from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.bookings.models import Booking, BookingItem
from apps.bookings.services import confirm_booking, create_booking, expire_stale_bookings, request_cancellation
from apps.core.test_utils import FakeSession, make_attendee, make_event
from apps.events.models import Seat, SeatReservation, TicketType
from apps.payments.models import Payment, Refund
from apps.tickets.models import QRCodeTicket


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", CELERY_TASK_ALWAYS_EAGER=True)
class BookingEngineTests(TestCase):
    def setUp(self):
        self.user = make_attendee()
        self.event, self.ticket_type = make_event(seated=True, capacity=2)
        self.seat = Seat.objects.filter(event=self.event).first()
        self.session_patch = patch(
            "apps.payments.services.StripeGateway.create_checkout_session",
            side_effect=lambda payment: FakeSession(payment),
        )
        self.session_patch.start()
        self.addCleanup(self.session_patch.stop)

    def _book(self, *, quantity=1, seat_ids=None):
        return create_booking(
            user=self.user,
            items=[{"ticket_type_id": self.ticket_type.id, "quantity": quantity}],
            seat_ids=seat_ids or [],
        )

    def test_reservation_holds_seat_and_confirmation_issues_ticket(self):
        booking, payment = self._book(seat_ids=[self.seat.id])
        self.assertEqual(booking.status, Booking.Status.PENDING_PAYMENT)
        self.seat.refresh_from_db()
        self.assertEqual(self.seat.status, Seat.Status.RESERVED)
        self.assertEqual(SeatReservation.objects.filter(booking=booking, status=SeatReservation.Status.ACTIVE).count(), 1)

        confirm_booking(booking)
        booking.refresh_from_db()
        payment.refresh_from_db()
        self.seat.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CONFIRMED)
        self.assertEqual(payment.status, Payment.Status.SUCCEEDED)
        self.assertEqual(self.seat.status, Seat.Status.SOLD)
        self.assertEqual(QRCodeTicket.objects.filter(booking=booking).count(), 1)
        attachments = [name for message in mail.outbox for name, _, _ in message.attachments]
        self.assertTrue(any(name.startswith("receipt-") for name in attachments))
        self.assertTrue(any(name.startswith("ticket-") for name in attachments))

    def test_double_booking_of_same_seat_is_prevented(self):
        self._book(seat_ids=[self.seat.id])
        with self.assertRaises(ValidationError):
            self._book(seat_ids=[self.seat.id])
        self.assertEqual(Booking.objects.count(), 1)

    def test_general_admission_capacity_is_enforced(self):
        self.ticket_type.is_seated = False
        self.ticket_type.quantity = 1
        self.ticket_type.save()
        self._book()
        with self.assertRaises(ValidationError):
            self._book()
        self.ticket_type.refresh_from_db()
        self.assertEqual(self.ticket_type.sold, 1)

    def test_cancellation_releases_inventory(self):
        booking, _ = self._book(seat_ids=[self.seat.id])
        confirm_booking(booking)
        refund = Refund.objects.create(payment=booking.payment, booking=booking, amount=booking.total)
        with patch("apps.payments.services.StripeGateway.create_refund", return_value=refund):
            cancelled, _ = request_cancellation(booking=booking, user=self.user, reason="Plans changed")

        self.seat.refresh_from_db()
        self.ticket_type.refresh_from_db()
        self.assertEqual(cancelled.status, Booking.Status.CANCELLED)
        self.assertEqual(self.seat.status, Seat.Status.AVAILABLE)
        self.assertEqual(self.ticket_type.sold, 0)

    def test_expired_reservation_releases_seat_and_cancels_booking(self):
        booking, _ = self._book(seat_ids=[self.seat.id])
        expired = timezone.now() - timedelta(minutes=1)
        booking.expires_at = expired
        booking.save(update_fields=["expires_at"])
        SeatReservation.objects.filter(booking=booking).update(expires_at=expired)

        expire_stale_bookings()

        booking.refresh_from_db()
        self.seat.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.EXPIRED)
        self.assertEqual(self.seat.status, Seat.Status.AVAILABLE)
        self.assertEqual(
            SeatReservation.objects.filter(booking=booking, status=SeatReservation.Status.RELEASED).count(), 1
        )
