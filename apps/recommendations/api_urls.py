from django.urls import path

from . import api_views

urlpatterns = [
    path("recommendations/", api_views.recommendations, name="api-recommendations"),
]
