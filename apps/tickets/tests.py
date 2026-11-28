from unittest.mock import patch

from django.test import TestCase, override_settings

from apps.bookings.services import confirm_booking, create_booking
from apps.core.test_utils import FakeSession, make_attendee, make_event, make_organizer
from apps.tickets.models import CheckInRecord, QRCodeTicket
from apps.tickets.services import verify_ticket_payload


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", CELERY_TASK_ALWAYS_EAGER=True)
class QRVerificationTests(TestCase):
    def setUp(self):
        self.attendee = make_attendee()
        self.organizer, _ = make_organizer(email="scan-organizer@test.local")
        self.event, self.ticket_type = make_event(organizer=self.organizer, seated=False, capacity=4)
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

    def test_ticket_has_signed_unique_qr_payload(self):
        self.assertTrue(self.ticket.payload.startswith("EVENTORA|"))
        self.assertTrue(self.ticket.is_payload_valid(self.ticket.payload))
        self.assertTrue(self.ticket.qr_image)
        self.assertTrue(self.ticket.pdf_file)

    def test_verification_succeeds_once_and_blocks_duplicates(self):
        ticket, result, message = verify_ticket_payload(self.ticket.payload, scanner=self.organizer)
        self.assertEqual(result, CheckInRecord.Result.SUCCESS)
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.status, QRCodeTicket.Status.CHECKED_IN)
        self.assertEqual(CheckInRecord.objects.filter(ticket=self.ticket).count(), 1)

        _, result, _ = verify_ticket_payload(self.ticket.payload, scanner=self.organizer)
        self.assertEqual(result, CheckInRecord.Result.DUPLICATE)
        self.assertEqual(CheckInRecord.objects.count(), 1)

    def test_invalid_signature_is_rejected(self):
        ticket, result, _ = verify_ticket_payload(self.ticket.payload + "tampered", scanner=self.organizer)
        self.assertIsNone(ticket)
        self.assertEqual(result, CheckInRecord.Result.INVALID)

    def test_api_verification_requires_organizer_and_records_attendance(self):
        self.client.force_login(self.organizer)
        response = self.client.post(
            "/api/tickets/verify/", {"payload": self.ticket.payload}, content_type="application/json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["result"], "success")
        self.assertEqual(CheckInRecord.objects.filter(event=self.event).count(), 1)

        response = self.client.post(
            "/api/tickets/verify/", {"payload": self.ticket.payload}, content_type="application/json"
        )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["result"], "duplicate")

    def test_attendee_cannot_verify_tickets(self):
        self.client.force_login(self.attendee)
        response = self.client.post(
            "/api/tickets/verify/", {"payload": self.ticket.payload}, content_type="application/json"
        )
        self.assertEqual(response.status_code, 403)

    def test_ticket_api_exposes_seat_label_safely(self):
        self.client.force_login(self.attendee)
        response = self.client.get("/api/tickets/")
        self.assertEqual(response.status_code, 200)
        tickets = response.data["results"] if isinstance(response.data, dict) else response.data
        self.assertEqual(len(tickets), 1)
        self.assertIsNone(tickets[0]["seat_label"])
        self.assertEqual(tickets[0]["ticket_type_name"], "General Admission")

    def test_ticket_calendar_download(self):
        self.client.force_login(self.attendee)
        response = self.client.get(f"/api/tickets/{self.ticket.id}/calendar/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/calendar", response["Content-Type"])
        self.assertIn(b"BEGIN:VCALENDAR", response.content)
        self.assertIn(str(self.ticket.token).encode(), response.content)
