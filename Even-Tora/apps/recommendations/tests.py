from django.test import TestCase

from apps.core.test_utils import make_attendee, make_event
from apps.recommendations.services import recommendations_for


class RecommendationTests(TestCase):
    def test_recommendations_explain_relevance(self):
        user = make_attendee()
        event, _ = make_event(title="Interesting Night", days=4)
        user.attendee_profile.interests.add(event.category)
        user.attendee_profile.preferred_location = "Test City"
        user.attendee_profile.save()

        results = recommendations_for(user, limit=5)
        self.assertTrue(results)
        self.assertEqual(results[0]["event"].id, event.id)
        reasons = " ".join(results[0]["reasons"])
        self.assertIn("Matches your interest", reasons)
        self.assertIn("preferred location", reasons)
