from unittest.mock import patch

from django.test import TestCase, override_settings

from apps.bookings.models import Booking
from apps.bookings.services import confirm_booking, create_booking
from apps.core.test_utils import FakeSession, make_attendee, make_event
from apps.payments.models import Payment, Refund
from apps.tickets.models import QRCodeTicket


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    CELERY_TASK_ALWAYS_EAGER=True,
    STRIPE_WEBHOOK_SECRET="whsec_test",
    STRIPE_SECRET_KEY="sk_test_eventora",
)
class PaymentVerificationTests(TestCase):
    def setUp(self):
        self.user = make_attendee()
        self.client.force_login(self.user)
        self.event, self.ticket_type = make_event(capacity=4)
        patcher = patch(
            "apps.payments.services.StripeGateway.create_checkout_session",
            side_effect=lambda payment: FakeSession(payment),
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.booking, self.payment = create_booking(
            user=self.user, items=[{"ticket_type_id": self.ticket_type.id, "quantity": 1}]
        )

    def _webhook(self, event):
        with patch("apps.payments.services.stripe.Webhook.construct_event", return_value=event):
            return self.client.post(
                "/api/payments/webhook/stripe/",
                data="{}",
                content_type="application/json",
                HTTP_STRIPE_SIGNATURE="test_signature",
            )

    def test_signed_webhook_confirms_paid_booking(self):
        event = {
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "id": self.payment.provider_order_id,
                    "payment_status": "paid",
                    "payment_intent": "pi_test_success",
                    "metadata": {"booking_id": str(self.booking.id)},
                }
            },
        }
        response = self._webhook(event)
        self.assertEqual(response.status_code, 200, response.data)
        self.booking.refresh_from_db()
        self.payment.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.CONFIRMED)
        self.assertEqual(self.payment.status, Payment.Status.SUCCEEDED)
        self.assertEqual(QRCodeTicket.objects.filter(booking=self.booking).count(), 1)

    def test_verify_session_endpoint_confirms_only_paid_sessions(self):
        session_data = {
            "id": self.payment.provider_order_id,
            "payment_status": "paid",
            "payment_intent": "pi_test_verify",
            "metadata": {"booking_id": str(self.booking.id)},
        }
        with patch("apps.payments.services.StripeGateway.retrieve_session", return_value=session_data):
            response = self.client.post(
                "/api/payments/verify-session/", {"session_id": self.payment.provider_order_id}, content_type="application/json"
            )
        self.assertEqual(response.status_code, 200, response.data)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.CONFIRMED)

    def test_refund_webhook_marks_refund_completed_and_voids_tickets(self):
        confirm_booking(self.booking, payment_data={"payment_intent": "pi_test_refund"})
        refund = Refund.objects.create(
            payment=self.payment,
            booking=self.booking,
            provider_refund_id="re_test_refund",
            amount=self.booking.total,
        )
        event = {
            "type": "charge.refunded",
            "data": {
                "object": {
                    "payment_intent": "pi_test_refund",
                    "refunds": {"data": [{"id": "re_test_refund", "amount": int(self.booking.total * 100), "status": "succeeded"}]},
                }
            },
        }
        response = self._webhook(event)
        self.assertEqual(response.status_code, 200, response.data)
        refund.refresh_from_db()
        self.payment.refresh_from_db()
        self.booking.refresh_from_db()
        self.assertEqual(refund.status, Refund.Status.COMPLETED)
        self.assertEqual(self.payment.status, Payment.Status.REFUNDED)
        self.assertEqual(self.booking.status, Booking.Status.REFUNDED)
        self.assertTrue(all(ticket.status == QRCodeTicket.Status.VOID for ticket in self.booking.tickets.all()))

    def test_payment_failed_webhook_records_failure_without_confirming_booking(self):
        self.payment.provider_payment_id = "pi_test_failed"
        self.payment.save(update_fields=["provider_payment_id"])
        event = {
            "type": "payment_intent.payment_failed",
            "data": {
                "object": {
                    "id": "pi_test_failed",
                    "last_payment_error": {"message": "Your card was declined."},
                }
            },
        }
        response = self._webhook(event)
        self.assertEqual(response.status_code, 200, response.data)
        self.payment.refresh_from_db()
        self.booking.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.FAILED)
        self.assertEqual(self.payment.failure_message, "Your card was declined.")
        self.assertEqual(self.booking.status, Booking.Status.PENDING_PAYMENT)
