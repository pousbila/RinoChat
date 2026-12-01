"""Modèles StatusView et StatusExclusion — vues (anonymisables à 7 j) et masquage."""

import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class StatusView(models.Model):
    """Trace de consultation d'un statut par un contact (anonymisée après 7 jours)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    status = models.ForeignKey(
        "statuses.Status",
        on_delete=models.CASCADE,
        related_name="views",
    )
    viewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="status_views",
    )
    viewed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "statuses_view"
        verbose_name = "vue de statut"
        verbose_name_plural = "vues de statuts"
        constraints = [
            models.UniqueConstraint(
                fields=["status", "viewer"],
                condition=Q(viewer__isnull=False),
                name="unique_status_viewer",
            ),
        ]
        indexes = [
            models.Index(fields=["viewed_at"], name="idx_status_view_viewed_at"),
        ]

    def __str__(self):
        return f"View({self.status_id} by {self.viewer_id})"


class StatusExclusion(models.Model):
    """Masquage / exclusion de statuts entre deux utilisateurs (PRD STA-05)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="status_exclusions",
    )
    excluded_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="excluded_from_statuses",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "statuses_exclusion"
        constraints = [
            models.UniqueConstraint(fields=["user", "excluded_user"], name="unique_status_exclusion"),
        ]
