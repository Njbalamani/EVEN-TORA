from django.urls import path
from rest_framework.schemas import get_schema_view

from . import api_views

schema_view = get_schema_view(
    title="Eventora API",
    description="Event discovery, booking, payment, ticketing and organizer APIs.",
    version="1.0.0",
    public=True,
)

urlpatterns = [
    path("health/", api_views.health, name="api-health"),
    path("notifications/", api_views.NotificationAPIView.as_view(), name="api-notifications"),
    path("schema/", schema_view, name="api-schema"),
    path("docs/", api_views.api_docs, name="api-docs"),
]
