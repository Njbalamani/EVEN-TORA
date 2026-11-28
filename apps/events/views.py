from django.shortcuts import get_object_or_404, render

from .models import Event


def event_detail(request, slug):
    event = get_object_or_404(
        Event.objects.select_related("category", "venue", "organizer").prefetch_related("ticket_types", "seats"),
        slug=slug,
    )
    if event.status != Event.Status.PUBLISHED:
        allowed = request.user.is_authenticated and (
            request.user.is_superuser
            or (request.user.is_organizer and event.organizer.user_id == request.user.id)
        )
        if not allowed:
            return render(request, "error.html", {"code": 404, "message": "This event is not available."}, status=404)
    return render(request, "event_detail.html", {"event": event})
