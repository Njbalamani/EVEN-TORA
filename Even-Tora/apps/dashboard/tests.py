from unittest.mock import patch

from django.test import TestCase, override_settings

from apps.bookings.services import confirm_booking, create_booking
from apps.core.models import AuditLog, Notification
from apps.core.test_utils import FakeSession, make_attendee, make_event, make_organizer
from apps.events.models import Review
from apps.payments.models import Refund
from apps.tickets.models import QRCodeTicket
from apps.tickets.services import verify_ticket_payload


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", CELERY_TASK_ALWAYS_EAGER=True)
class OrganizerManagementTests(TestCase):
    def setUp(self):
        self.attendee = make_attendee()
        self.organizer, _ = make_organizer()
        self.event, self.ticket_type = make_event(organizer=self.organizer, capacity=4)
        patcher = patch(
            "apps.payments.services.StripeGateway.create_checkout_session",
            side_effect=lambda payment: FakeSession(payment),
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.booking, _ = create_booking(
            user=self.attendee, items=[{"ticket_type_id": self.ticket_type.id, "quantity": 1}]
        )
        confirm_booking(self.booking)
        self.ticket = QRCodeTicket.objects.get(booking=self.booking)
        verify_ticket_payload(self.ticket.payload, scanner=self.organizer)

    def test_organizer_bookings_endpoint_lists_attendee_and_ticket_counts(self):
        self.client.force_login(self.organizer)
        response = self.client.get("/api/dashboard/organizer/bookings/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["results"]), 1)
        item = response.data["results"][0]
        self.assertEqual(item["reference"], self.booking.reference)
        self.assertEqual(item["attendee_email"], self.attendee.email)
        self.assertEqual(item["tickets"], 1)
        self.assertEqual(item["checked_in"], 1)
        self.assertTrue(item["can_cancel"])

    def test_organizer_checkins_endpoint_lists_checked_in_ticket(self):
        self.client.force_login(self.organizer)
        response = self.client.get("/api/dashboard/organizer/check-ins/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["results"]), 1)
        item = response.data["results"][0]
        self.assertEqual(item["status"], QRCodeTicket.Status.CHECKED_IN)
        self.assertIsNotNone(item["checked_in_at"])
        self.assertEqual(item["event_title"], self.event.title)

    def test_organizer_can_export_bookings_as_csv(self):
        self.client.force_login(self.organizer)
        response = self.client.get("/api/dashboard/organizer/bookings/export/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
        content = response.content.decode()
        self.assertIn(self.booking.reference, content)
        self.assertIn(self.attendee.email, content)
        self.assertTrue(AuditLog.objects.filter(action="bookings.exported").exists())

    def test_attendee_summary_marks_confirmed_booking_as_cancellable(self):
        self.client.force_login(self.attendee)
        response = self.client.get("/api/dashboard/attendee/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["upcoming"][0]["can_cancel"])

    def test_attendee_can_cancel_through_api(self):
        self.client.force_login(self.attendee)
        refund = Refund.objects.create(
            payment=self.booking.payment,
            booking=self.booking,
            amount=self.booking.total,
            provider_refund_id="re_test_dashboard",
        )
        with patch(
            "apps.payments.services.StripeGateway.create_refund",
            return_value=refund,
        ):
            response = self.client.post(
                f"/api/bookings/{self.booking.id}/cancel/",
                {"reason": "Plans changed"},
                content_type="application/json",
            )
        self.assertEqual(response.status_code, 200)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, self.booking.Status.CANCELLED)

    def test_organizer_review_moderation_publishes_review_and_notifies_attendee(self):
        review = Review.objects.create(
            event=self.event,
            user=self.attendee,
            rating=5,
            comment="Excellent event.",
        )
        self.client.force_login(self.organizer)
        listing = self.client.get("/api/dashboard/organizer/reviews/")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(len(listing.data["results"]), 1)
        self.assertFalse(listing.data["results"][0]["is_approved"])

        response = self.client.post(
            "/api/dashboard/organizer/reviews/",
            {"review_id": review.id, "approved": True},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        review.refresh_from_db()
        self.assertTrue(review.is_approved)
        self.assertTrue(
            Notification.objects.filter(
                user=self.attendee,
                title="Your review was published",
                notification_type=Notification.Type.EVENT,
            ).exists()
        )

    def test_attendee_cannot_moderate_reviews(self):
        review = Review.objects.create(
            event=self.event,
            user=self.attendee,
            rating=4,
            comment="Good event.",
        )
        self.client.force_login(self.attendee)
        response = self.client.post(
            "/api/dashboard/organizer/reviews/",
            {"review_id": review.id, "approved": True},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)
        review.refresh_from_db()
        self.assertFalse(review.is_approved)
