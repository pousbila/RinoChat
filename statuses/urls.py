"""Routes de l'app statuses (API + page HTML fil de statuts)."""

from django.urls import path

from statuses.views.status import (
    StatusFeedPageView,
    StatusHideContactAPIView,
    StatusListCreateAPIView,
    StatusViewAPIView,
)

app_name = "statuses"

urlpatterns = [
    path("", StatusListCreateAPIView.as_view(), name="status-list"),
    path("<uuid:status_id>/view/", StatusViewAPIView.as_view(), name="status-view"),
    path("hide/<uuid:user_id>/", StatusHideContactAPIView.as_view(), name="status-hide"),
    path("feed/", StatusFeedPageView.as_view(), name="status-feed"),
]
