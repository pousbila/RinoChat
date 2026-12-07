"""Routes de l'app statuses (API + page HTML fil de statuts)."""

from django.urls import path

from statuses.views.status import (
    StatusDeleteAPIView,
    StatusFeedPageView,
    StatusHideContactAPIView,
    StatusListCreateAPIView,
    StatusReplyAPIView,
    StatusViewAPIView,
)

app_name = "statuses"

urlpatterns = [
    path("", StatusListCreateAPIView.as_view(), name="status-list"),
    path("<uuid:status_id>/", StatusDeleteAPIView.as_view(), name="status-delete"),
    path("<uuid:status_id>/reply/", StatusReplyAPIView.as_view(), name="status-reply"),
    path("<uuid:status_id>/view/", StatusViewAPIView.as_view(), name="status-view"),
    path("hide/<uuid:user_id>/", StatusHideContactAPIView.as_view(), name="status-hide"),
    path("feed/", StatusFeedPageView.as_view(), name="status-feed"),
]
