from django.db.models import Count, Q
from django.utils import timezone

from apps.events.models import Event


def recommendations_for(user, limit=8):
    interest_ids = set(user.attendee_profile.interests.values_list("id", flat=True)) if hasattr(user, "attendee_profile") else set()
    interest_names = set(user.attendee_profile.interests.values_list("name", flat=True)) if hasattr(user, "attendee_profile") else set()
    past_categories = set(
        Event.objects.filter(bookings__user=user, bookings__status="confirmed").values_list("category_id", flat=True).distinct()
    )
    preferred_location = ""
    if hasattr(user, "attendee_profile"):
        preferred_location = (user.attendee_profile.preferred_location or "").lower()

    events = (
        Event.objects.filter(status=Event.Status.PUBLISHED, start_datetime__gte=timezone.now())
        .select_related("category", "venue", "organizer")
        .annotate(booking_count=Count("bookings", filter=Q(bookings__status="confirmed"), distinct=True))
        .order_by("start_datetime")
    )

    results = []
    for event in events:
        score = 0
        reasons = []
        if event.category_id in interest_ids:
            score += 50
            reasons.append(f"Matches your interest in {event.category.name}")
        if event.category_id in past_categories:
            score += 20
            reasons.append("Similar to events you booked before")
        if preferred_location and preferred_location in event.venue.city.lower():
            score += 15
            reasons.append(f"Near your preferred location, {event.venue.city}")
        tag_overlap = interest_names.intersection({tag.lower() for tag in event.tag_list})
        if tag_overlap:
            score += 10
            reasons.append("Shares tags with topics you follow")
        if event.featured:
            score += 5
            reasons.append("Featured event")
        if event.booking_count:
            score += min(event.booking_count, 10)
            if event.booking_count >= 5:
                reasons.append("Popular with attendees")
        if not reasons:
            reasons.append("Upcoming event you may enjoy")
        results.append({"event": event, "score": score, "reasons": reasons[:3]})

    results.sort(key=lambda item: (-item["score"], item["event"].start_datetime))
    return results[:limit]
