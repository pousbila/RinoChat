"""Vues API et HTML V2.2 pour les signalements (Report) et le journal d'audit de modération."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import redirect, render
from django.views import View
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from chat.models import Message
from communities.models import Community
from core.enums import ReportReason, ReportStatus
from moderation.models import ModerationAuditLog
from moderation.services.reports import create_report, list_reports_for_moderator, resolve_report


class ReportListCreateAPIView(APIView):
    """GET/POST /api/moderation/reports/ — déposer un signalement ou consulter la file modération."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        reports = list_reports_for_moderator(request.user)
        return Response(
            {
                "results": [
                    {
                        "id": str(r.id),
                        "reason": r.reason,
                        "details": r.details,
                        "status": r.status,
                        "reporter": r.reporter.display_name,
                        "reported_user": r.reported_user.display_name if r.reported_user else None,
                        "created_at": r.created_at.isoformat(),
                    }
                    for r in reports
                ]
            }
        )

    def post(self, request):
        target_user = User.objects.filter(pk=request.data.get("reported_user_id")).first() if request.data.get("reported_user_id") else None
        target_msg = Message.objects.filter(pk=request.data.get("reported_message_id")).first() if request.data.get("reported_message_id") else None
        comm = Community.objects.filter(pk=request.data.get("community_id")).first() if request.data.get("community_id") else None
        report = create_report(
            request.user,
            reason=request.data.get("reason", ReportReason.OTHER),
            details=request.data.get("details", ""),
            reported_user=target_user,
            reported_message=target_msg,
            community=comm,
        )
        return Response({"id": str(report.id), "status": report.status}, status=status.HTTP_201_CREATED)


class ReportResolveAPIView(APIView):
    """PATCH /api/moderation/reports/<report_id>/ — résoudre ou rejeter un signalement."""

    permission_classes = [IsAuthenticated]

    def patch(self, request, report_id):
        report = resolve_report(
            request.user,
            report_id,
            new_status=request.data.get("status", ReportStatus.RESOLVED),
            note=request.data.get("note", ""),
        )
        return Response({"id": str(report.id), "status": report.status})


class ModerationReportsPageView(LoginRequiredMixin, View):
    """Page HTML /api/moderation/reports/page/ — file de signalements et journal d'audit."""

    template_name = "moderation/reports.html"

    def get(self, request):
        reports = list_reports_for_moderator(request.user)
        audit_logs = ModerationAuditLog.objects.select_related("actor")[:40]
        return render(
            request,
            self.template_name,
            {"reports": reports, "audit_logs": audit_logs},
        )

    def post(self, request):
        try:
            resolve_report(
                request.user,
                request.POST.get("report_id"),
                new_status=request.POST.get("status", ReportStatus.RESOLVED),
                note=request.POST.get("note", ""),
            )
            messages.success(request, "Signalement mis à jour.")
        except (ValidationError, PermissionDenied) as exc:
            messages.error(request, str(exc))
        return redirect("moderation:reports-page")
