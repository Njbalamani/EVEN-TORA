from django.conf import settings
from django.test import TestCase
from django.urls import reverse
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.test import APIRequestFactory

from apps.core.api import custom_exception_handler
from apps.core.models import Notification, create_notification
from apps.core.test_utils import make_attendee, make_event, make_organizer
from apps.events.models import Event


class NotificationAPITests(TestCase):
    def setUp(self):
        self.user = make_attendee()
        self.client.force_login(self.user)

    def test_notifications_are_listed_and_marked_read(self):
        first = create_notification(user=self.user, title="Booking confirmed", message="Your tickets are ready.")
        second = create_notification(user=self.user, title="Event update", message="Doors open at 7 PM.")
        response = self.client.get("/api/notifications/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["unread_count"], 2)
        self.assertEqual(len(response.data["results"]), 2)

        response = self.client.post("/api/notifications/", {"ids": [first.id]}, content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["updated"], 1)
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertTrue(first.is_read)
        self.assertFalse(second.is_read)
        self.assertIsNotNone(first.read_at)

        response = self.client.post("/api/notifications/", {"all": True}, content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["unread_count"], 0)
        self.assertEqual(Notification.objects.filter(user=self.user, is_read=False).count(), 0)

    def test_notifications_are_scoped_to_current_user(self):
        own = create_notification(user=self.user, title="Own", message="Visible")
        other = create_notification(user=make_attendee("other@test.local"), title="Other", message="Hidden")
        response = self.client.post("/api/notifications/", {"ids": [other.id]}, content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["updated"], 0)
        other.refresh_from_db()
        self.assertFalse(other.is_read)
        self.assertTrue(own.is_read is False)


class PublicWebSurfacesTests(TestCase):
    def test_robots_txt_blocks_private_areas_and_points_to_sitemap(self):
        response = self.client.get("/robots.txt")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Disallow: /admin/")
        self.assertContains(response, "Disallow: /api/")
        self.assertContains(response, f"Sitemap: {settings.SITE_URL.rstrip('/')}/sitemap.xml")

    def test_sitemap_lists_published_events_only(self):
        organizer, _ = make_organizer()
        published, _ = make_event(organizer=organizer, title="Sitemap Event")
        draft, _ = make_event(organizer=organizer, title="Hidden Draft Event")
        draft.status = Event.Status.DRAFT
        draft.save(update_fields=["status"])

        response = self.client.get("/sitemap.xml")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("event_detail", args=[published.slug]))
        self.assertNotContains(response, draft.slug)

    def test_base_template_exposes_accessibility_and_metadata(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="main-content"')
        self.assertContains(response, 'class="skip-link"')
        self.assertContains(response, 'property="og:site_name"')
        self.assertContains(response, 'rel="icon"')


class ApiInfrastructureTests(TestCase):
    def test_health_checks_database_and_celery(self):
        response = self.client.get("/api/health/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("X-Request-ID", response)
        self.assertEqual(response.data["status"], "ok")
        self.assertEqual(response.data["checks"]["database"], "ok")
        self.assertEqual(response.data["checks"]["celery"], "configured")

    def test_exception_handler_returns_consistent_envelope(self):
        response = custom_exception_handler(
            ValidationError({"email": ["Enter a valid email address."]}),
            {"request": APIRequestFactory().get("/api/test/")},
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "validation_error")
        self.assertEqual(response.data["detail"], "Validation failed.")
        self.assertIn("errors", response.data)

    def test_exception_handler_uses_stable_not_found_code(self):
        response = custom_exception_handler(
            NotFound(),
            {"request": APIRequestFactory().get("/api/missing/")},
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data["code"], "not_found")


class ApiDocumentationTests(TestCase):
    def test_openapi_schema_is_public(self):
        response = self.client.get("/api/schema/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("openapi", response.data)
        self.assertIn("paths", response.data)
        self.assertIn("/api/health/", response.data["paths"])

    def test_swagger_docs_are_public(self):
        response = self.client.get("/api/docs/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "swagger-ui")


class AccessibilityPolishTests(TestCase):
    def test_register_role_switch_uses_buttons(self):
        response = self.client.get("/register/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'type="button" data-role="attendee" aria-pressed="true"')
        self.assertContains(response, 'type="button" data-role="organizer" aria-pressed="false"')

    def test_organizer_dashboard_avoids_inline_handlers(self):
        organizer, _ = make_organizer()
        self.client.force_login(organizer)
        response = self.client.get("/dashboard/organizer/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="create-event-trigger"')
        self.assertNotContains(response, "onclick=")

    def test_home_exposes_live_regions_and_decorative_canvas(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'role="status" aria-live="polite"')
        self.assertContains(response, 'id="hero-three" class="eventora-canvas" aria-hidden="true"')
