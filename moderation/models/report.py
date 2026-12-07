"""Modèles de modération V2.2 : signalements (Report) et journal d'audit."""

import uuid

from django.conf import settings
from django.db import models

from core.enums import ReportReason, ReportStatus


class Report(models.Model):
    """Signalement d'un utilisateur ou d'un message pour la file de modération."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="filed_reports",
    )
    reported_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="received_reports",
    )
    reported_message = models.ForeignKey(
        "chat.Message",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reports",
    )
    community = models.ForeignKey(
        "communities.Community",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reports",
    )
    reason = models.CharField(max_length=24, choices=ReportReason.choices, default=ReportReason.OTHER)
    details = models.TextField(max_length=500, blank=True, default="")
    status = models.CharField(max_length=16, choices=ReportStatus.choices, default=ReportStatus.OPEN)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviewed_reports",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "moderation_report"
        verbose_name = "signalement"
        verbose_name_plural = "signalements"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "-created_at"], name="idx_report_status_created"),
        ]

    def __str__(self):
        return f"Report({self.reason}:{self.status})"


class ModerationAuditLog(models.Model):
    """Journal d'audit immuable des actions de modération (ban, résolution, mode lent…)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="moderation_actions",
    )
    action = models.CharField(max_length=64)
    target_type = models.CharField(max_length=32)
    target_id = models.CharField(max_length=64)
    details = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "moderation_audit_log"
        verbose_name = "journal de modération"
        verbose_name_plural = "journaux de modération"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.action} ({self.target_type}:{self.target_id})"
