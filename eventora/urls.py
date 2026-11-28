from django.conf import settings
from django.urls import path, include
from django.contrib import admin

from apps.core import views as core_views
from apps.accounts import views as account_views
from apps.events import views as event_views
from apps.bookings import views as booking_views
from apps.payments import views as payment_views
from apps.tickets import views as ticket_views
from apps.dashboard import views as dashboard_views
from apps.recommendations import views as recommendation_views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("robots.txt", core_views.robots_txt, name="robots_txt"),
    path("sitemap.xml", core_views.sitemap_xml, name="sitemap_xml"),
    path("", core_views.home, name="home"),
    path("events/<slug:slug>/", event_views.event_detail, name="event_detail"),
    path("login/", account_views.login_page, name="login"),
    path("register/", account_views.register_page, name="register"),
    path("logout/", account_views.logout_view, name="logout"),
    path("profile/", account_views.profile_page, name="profile"),
    path("dashboard/", dashboard_views.attendee_dashboard, name="attendee_dashboard"),
    path("dashboard/organizer/", dashboard_views.organizer_dashboard, name="organizer_dashboard"),
    path("checkout/<str:reference>/", booking_views.checkout_page, name="checkout"),
    path("booking/<str:reference>/", booking_views.booking_detail_page, name="booking_detail"),
    path("payment/success/", payment_views.payment_success_page, name="payment_success"),
    path("tickets/<uuid:token>/", ticket_views.ticket_page, name="ticket_page"),
    path("scan/", ticket_views.scan_page, name="scan"),
    path("api/", include("apps.core.api_urls")),
    path("api/", include("apps.accounts.api_urls")),
    path("api/", include("apps.events.api_urls")),
    path("api/", include("apps.bookings.api_urls")),
    path("api/", include("apps.payments.api_urls")),
    path("api/", include("apps.tickets.api_urls")),
    path("api/", include("apps.dashboard.api_urls")),
    path("api/", include("apps.recommendations.api_urls")),
]

handler404 = "apps.core.views.handler404"
handler500 = "apps.core.views.handler500"

if settings.DEBUG:
    from django.conf.urls.static import static

    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
