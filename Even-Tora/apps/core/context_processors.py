from django.conf import settings


def site_settings(request):
    return {
        "site_name": "Eventora",
        "site_url": settings.SITE_URL,
        "site_description": "Discover curated events, reserve tickets securely, and enter with verified QR passes.",
        "stripe_publishable_key": settings.STRIPE_PUBLISHABLE_KEY,
        "reservation_minutes": settings.RESERVATION_MINUTES,
        "service_fee_percent": settings.SERVICE_FEE_PERCENT,
    }
