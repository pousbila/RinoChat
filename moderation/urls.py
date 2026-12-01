"""Routes de l'app moderation (API + HTML)."""

from django.urls import path

from moderation.views.blocked_user import (
    BlockedUserListCreateAPIView,
    BlockedUsersPageView,
    UnblockUserAPIView,
)

app_name = "moderation"

urlpatterns = [
    path("blocks/", BlockedUserListCreateAPIView.as_view(), name="block-list"),
    path("blocks/<uuid:user_id>/", UnblockUserAPIView.as_view(), name="unblock"),
    path("blocked/", BlockedUsersPageView.as_view(), name="blocked-users-page"),
]
