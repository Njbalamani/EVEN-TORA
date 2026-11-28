from rest_framework.routers import DefaultRouter

from . import api_views

router = DefaultRouter()
router.register("tickets", api_views.TicketViewSet, basename="ticket")
router.register("check-ins", api_views.CheckInViewSet, basename="check-in")

urlpatterns = router.urls
