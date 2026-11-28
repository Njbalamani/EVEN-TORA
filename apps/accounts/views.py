from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from apps.accounts.serializers import RegisterSerializer
from apps.events.models import EventCategory


def login_page(request):
    if request.user.is_authenticated:
        return redirect("home")
    return render(request, "auth/login.html")


def register_page(request):
    if request.user.is_authenticated:
        return redirect("home")
    return render(request, "auth/register.html", {"categories": EventCategory.objects.all()})


def logout_view(request):
    from django.contrib.auth import logout

    logout(request)
    return redirect("home")


@login_required
def profile_page(request):
    return render(request, "auth/profile.html", {"categories": EventCategory.objects.all()})
