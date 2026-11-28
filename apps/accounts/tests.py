from django.test import TestCase

from apps.accounts.models import AttendeeProfile, CustomUser, OrganizerProfile
from apps.core.test_utils import make_attendee, make_organizer
from apps.events.models import EventCategory


class UserManagementTests(TestCase):
    def test_registration_creates_correct_profile_and_role(self):
        response = self.client.post(
            "/api/auth/register/",
            {
                "email": "new@test.local",
                "username": "newuser",
                "password": "Eventora123!",
                "password2": "Eventora123!",
                "role": "organizer",
                "organization_name": "New Events Co",
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        user = CustomUser.objects.get(email="new@test.local")
        self.assertEqual(user.role, CustomUser.Role.ORGANIZER)
        self.assertTrue(hasattr(user, "organizer_profile"))
        self.assertEqual(user.organizer_profile.organization_name, "New Events Co")

    def test_attendee_registration_creates_attendee_profile(self):
        response = self.client.post(
            "/api/auth/register/",
            {
                "email": "guest@test.local",
                "username": "guest",
                "password": "Eventora123!",
                "password2": "Eventora123!",
                "role": "attendee",
                "preferred_location": "Boston",
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        profile = AttendeeProfile.objects.get(user__email="guest@test.local")
        self.assertEqual(profile.preferred_location, "Boston")
        self.assertFalse(OrganizerProfile.objects.filter(user__email="guest@test.local").exists())

    def test_attendee_can_update_profile_and_interests(self):
        user = make_attendee()
        category = EventCategory.objects.create(name="Jazz", slug="jazz")
        self.client.force_login(user)
        response = self.client.patch(
            "/api/auth/me/",
            {
                "first_name": "Ada",
                "phone": "+15550100",
                "preferred_location": "Boston",
                "bio": "Live music enthusiast.",
                "interests": [category.id],
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        user.refresh_from_db()
        self.assertEqual(user.first_name, "Ada")
        profile = AttendeeProfile.objects.get(user=user)
        self.assertEqual(profile.preferred_location, "Boston")
        self.assertEqual(profile.bio, "Live music enthusiast.")
        self.assertEqual(list(profile.interests.values_list("id", flat=True)), [category.id])

    def test_organizer_can_update_organization_details(self):
        user, _ = make_organizer()
        self.client.force_login(user)
        response = self.client.patch(
            "/api/auth/me/",
            {"organization_name": "Grand Hall Productions", "website": "https://example.test"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        user.organizer_profile.refresh_from_db()
        self.assertEqual(user.organizer_profile.organization_name, "Grand Hall Productions")
        self.assertEqual(user.organizer_profile.website, "https://example.test")

    def test_profile_page_requires_authentication(self):
        response = self.client.get("/profile/")
        self.assertEqual(response.status_code, 302)
        user = make_attendee()
        self.client.force_login(user)
        response = self.client.get("/profile/")
        self.assertEqual(response.status_code, 200)
