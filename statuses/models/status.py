"""Modèle Status — publication éphémère de 24h (texte, image ou vidéo)."""

import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from core.enums import StatusType


class Status(models.Model):
    """Statut éphémère expirant automatiquement après 24 heures (SCHEMA.md / PRD §2.3)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="statuses",
    )
    type = models.CharField(max_length=16, choices=StatusType.choices, default=StatusType.TEXT)
    content = models.TextField(max_length=700, null=True, blank=True)
    media_url = models.CharField(max_length=500, null=True, blank=True)
    media_storage_path = models.CharField(max_length=500, null=True, blank=True)
    background_color = models.CharField(max_length=20, null=True, blank=True)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "statuses_status"
        verbose_name = "statut"
        verbose_name_plural = "statuts"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "expires_at"], name="idx_status_user_expires"),
            models.Index(fields=["expires_at"], name="idx_status_expires"),
        ]

    @property
    def is_expired(self) -> bool:
        return self.expires_at <= timezone.now()

    def __str__(self):
        return f"Status({self.type}:{self.id})"
