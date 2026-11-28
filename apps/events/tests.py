from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework import status

from apps.core.test_utils import make_attendee, make_event, make_organizer
from apps.events.models import Event


class EventManagementTests(TestCase):
    def setUp(self):
        self.organizer, _ = make_organizer()
        self.client.force_login(self.organizer)

    def test_organizer_can_create_and_publish_event(self):
        category = Event.objects.first().category if Event.objects.exists() else None
        from apps.events.models import EventCategory, Venue

        category = category or EventCategory.objects.create(name="Music", slug="music")
        venue, _ = Venue.objects.get_or_create(name="Hall", defaults={"city": "Boston"})
        start = timezone.now() + timedelta(days=5)
        payload = {
            "title": "Launch Night",
            "description": "A premium launch event.",
            "category": category.id,
            "venue": venue.id,
            "start_datetime": start.isoformat(),
            "end_datetime": (start + timedelta(hours=3)).isoformat(),
            "tags": "launch,premium",
            "ticket_types": [{"name": "General Admission", "price": "25.00", "quantity": 50, "max_per_order": 4}],
        }
        response = self.client.post("/api/events/", payload, content_type="application/json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        event = Event.objects.get(title="Launch Night")
        self.assertEqual(event.status, Event.Status.DRAFT)
        self.assertEqual(event.ticket_types.count(), 1)

        response = self.client.post(f"/api/events/{event.id}/publish/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        event.refresh_from_db()
        self.assertEqual(event.status, Event.Status.PUBLISHED)

    def test_organizer_can_update_event_and_ticket_types(self):
        event, ticket_type = make_event(organizer=self.organizer)
        payload = {
            "title": "Renamed Evening",
            "description": "An updated description.",
            "start_datetime": event.start_datetime.isoformat(),
            "end_datetime": event.end_datetime.isoformat(),
            "tags": "updated,premium",
            "ticket_types": [
                {
                    "id": ticket_type.id,
                    "name": "VIP Admission",
                    "price": "75.00",
                    "quantity": 12,
                    "max_per_order": 4,
                    "is_active": True,
                },
                {
                    "name": "Early Bird",
                    "price": "25.00",
                    "quantity": 6,
                    "max_per_order": 2,
                    "is_active": True,
                },
            ],
        }
        response = self.client.patch(
            f"/api/events/{event.id}/", payload, content_type="application/json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        event.refresh_from_db()
        ticket_type.refresh_from_db()
        self.assertEqual(event.title, "Renamed Evening")
        self.assertEqual(event.tags, "updated,premium")
        self.assertEqual(ticket_type.name, "VIP Admission")
        self.assertEqual(event.ticket_types.count(), 2)

    def test_ticket_quantity_cannot_drop_below_sold_tickets(self):
        event, ticket_type = make_event(organizer=self.organizer)
        ticket_type.sold = 2
        ticket_type.save(update_fields=["sold"])
        payload = {
            "title": event.title,
            "ticket_types": [
                {
                    "id": ticket_type.id,
                    "name": ticket_type.name,
                    "price": str(ticket_type.price),
                    "quantity": 1,
                    "max_per_order": ticket_type.max_per_order,
                    "is_active": True,
                }
            ],
        }
        response = self.client.patch(
            f"/api/events/{event.id}/", payload, content_type="application/json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class EventDiscoveryTests(TestCase):
    def setUp(self):
        self.organizer, _ = make_organizer()
        self.event, _ = make_event(title="Jazz in Blue", organizer=self.organizer, days=5)
        self.draft, _ = make_event(title="Hidden Draft", organizer=self.organizer, days=8)
        self.draft.status = Event.Status.DRAFT
        self.draft.save(update_fields=["status"])

    def test_discovery_returns_published_events_and_filters_by_query(self):
        response = self.client.get("/api/events/", {"q": "Jazz"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)

    def test_published_event_reviews_are_public(self):
        response = self.client.get(f"/api/events/{self.event.id}/reviews/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])

    def test_review_requires_confirmed_booking(self):
        attendee = make_attendee()
        self.client.force_login(attendee)
        response = self.client.post(
            f"/api/events/{self.event.id}/reviews/",
            {"rating": 5, "comment": "Wonderful evening."},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_published_event_calendar_download(self):
        response = self.client.get(f"/api/events/{self.event.id}/calendar/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("text/calendar", response["Content-Type"])
        self.assertIn(b"BEGIN:VCALENDAR", response.content)
        self.assertIn(b"Jazz in Blue", response.content)


    def test_discovery_hides_draft_events(self):
        response = self.client.get("/api/events/", {"q": "Hidden"})
        self.assertEqual(response.data["count"], 0)

    def test_discovery_filters_by_location_and_date(self):
        city = self.event.venue.city
        response = self.client.get(
            "/api/events/", {"location": city, "date_from": (timezone.now() + timedelta(days=1)).date().isoformat()}
        )
        self.assertEqual(response.data["count"], 1)
