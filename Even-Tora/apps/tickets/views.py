from django.shortcuts import get_object_or_404, redirect, render

from .models import QRCodeTicket


def _can_view(request, ticket):
    user = request.user
    return (
        user.is_superuser
        or ticket.attendee_id == user.id
        or (user.is_authenticated and user.is_organizer and ticket.booking.event.organizer.user_id == user.id)
    )


def ticket_page(request, token):
    if not request.user.is_authenticated:
        return redirect("login")
    ticket = get_object_or_404(
        QRCodeTicket.objects.select_related("booking", "booking__event", "booking__event__venue", "ticket_type", "seat"),
        token=token,
    )
    if not _can_view(request, ticket):
        return render(request, "error.html", {"code": 403, "message": "You cannot view this ticket."}, status=403)
    return render(request, "tickets/ticket.html", {"ticket": ticket})


def scan_page(request):
    if not request.user.is_authenticated:
        return redirect("login")
    if not (request.user.is_organizer or request.user.is_superuser):
        return redirect("attendee_dashboard")
    return render(request, "tickets/scan.html")
