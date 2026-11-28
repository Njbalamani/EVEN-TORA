from django.urls import path

from . import api_views

urlpatterns = [
    path("dashboard/organizer/", api_views.organizer_summary, name="api-organizer-dashboard"),
    path("dashboard/organizer/bookings/", api_views.organizer_bookings, name="api-organizer-bookings"),
    path("dashboard/organizer/bookings/export/", api_views.organizer_bookings_export, name="api-organizer-bookings-export"),
    path("dashboard/organizer/check-ins/", api_views.organizer_checkins, name="api-organizer-checkins"),
    path("dashboard/organizer/reviews/", api_views.organizer_reviews, name="api-organizer-reviews"),
    path("dashboard/attendee/", api_views.attendee_summary, name="api-attendee-dashboard"),
]
