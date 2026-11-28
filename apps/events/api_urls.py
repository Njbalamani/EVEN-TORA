from rest_framework.routers import DefaultRouter

from . import api_views

router = DefaultRouter()
router.register("event-categories", api_views.EventCategoryViewSet, basename="event-category")
router.register("venues", api_views.VenueViewSet, basename="venue")
router.register("events", api_views.EventViewSet, basename="event")
router.register("ticket-types", api_views.TicketTypeViewSet, basename="ticket-type")

urlpatterns = router.urls
