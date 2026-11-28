from django.shortcuts import get_object_or_404, redirect, render

from apps.bookings.models import Booking


def _can_view(request, booking):
    user = request.user
    return (
        user.is_superuser
        or booking.user_id == user.id
        or (user.is_authenticated and user.is_organizer and booking.event.organizer.user_id == user.id)
    )


def checkout_page(request, reference):
    if not request.user.is_authenticated:
        return redirect("login")
    booking = get_object_or_404(Booking.objects.select_related("event", "event__venue", "payment"), reference=reference)
    if not _can_view(request, booking):
        return render(request, "error.html", {"code": 403, "message": "You cannot access this booking."}, status=403)
    return render(request, "booking/checkout.html", {"booking": booking})


def booking_detail_page(request, reference):
    if not request.user.is_authenticated:
        return redirect("login")
    booking = get_object_or_404(Booking.objects.select_related("event", "event__venue", "payment"), reference=reference)
    if not _can_view(request, booking):
        return render(request, "error.html", {"code": 403, "message": "You cannot access this booking."}, status=403)
    return render(request, "booking/detail.html", {"booking": booking})
