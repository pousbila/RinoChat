"""Routes de l'app moderation (blocages, signalements Report & journal d'audit)."""

from django.urls import path

from moderation.views.blocked_user import (
    BlockedUserListCreateAPIView,
    BlockedUsersPageView,
    UnblockUserAPIView,
)
from moderation.views.reports import (
    ModerationReportsPageView,
    ReportListCreateAPIView,
    ReportResolveAPIView,
)

app_name = "moderation"

urlpatterns = [
    path("blocks/", BlockedUserListCreateAPIView.as_view(), name="block-list"),
    path("blocks/<uuid:user_id>/", UnblockUserAPIView.as_view(), name="unblock"),
    path("blocked/", BlockedUsersPageView.as_view(), name="blocked-users-page"),
    path("reports/", ReportListCreateAPIView.as_view(), name="report-list"),
    path("reports/<uuid:report_id>/", ReportResolveAPIView.as_view(), name="report-resolve"),
    path("reports/page/", ModerationReportsPageView.as_view(), name="reports-page"),
]
