from django.shortcuts import redirect, render

from apps.payments.services import verify_checkout_session


def payment_success_page(request):
    if not request.user.is_authenticated:
        return redirect("login")
    session_id = request.GET.get("session_id")
    error = None
    booking = None
    if session_id:
        try:
            booking = verify_checkout_session(session_id, user=request.user)
        except Exception as exc:
            error = str(exc)
    return render(request, "payment/success.html", {"booking": booking, "error": error})
