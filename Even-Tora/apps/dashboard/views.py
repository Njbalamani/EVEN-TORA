from django.shortcuts import redirect, render


def attendee_dashboard(request):
    if not request.user.is_authenticated:
        return redirect("login")
    return render(request, "dashboard/attendee.html", {"active_tab": "attendee"})


def organizer_dashboard(request):
    if not request.user.is_authenticated:
        return redirect("login")
    if not (request.user.is_organizer or request.user.is_superuser):
        return redirect("attendee_dashboard")
    return render(request, "dashboard/organizer.html", {"active_tab": "organizer"})
