from rest_framework.routers import DefaultRouter

from . import api_views

router = DefaultRouter()
router.register("bookings", api_views.BookingViewSet, basename="booking")

urlpatterns = router.urls
