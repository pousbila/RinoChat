"""Modèles de sécurité V2.3 : sessions appareils actifs et bots/webhooks."""

import uuid

from django.conf import settings
from django.db import models


class UserDeviceSession(models.Model):
    """Session/appareil actif d'un utilisateur avec révocation à distance."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="device_sessions",
    )
    session_key = models.CharField(max_length=64, db_index=True)
    device_label = models.CharField(max_length=120, default="Navigateur Web")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    last_active_at = models.DateTimeField(auto_now=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_device_session"
        verbose_name = "session appareil"
        verbose_name_plural = "sessions appareils"
        ordering = ["-last_active_at"]
        indexes = [
            models.Index(fields=["user", "revoked_at"], name="idx_device_session_user"),
        ]

    def __str__(self):
        return f"{self.device_label} ({self.user_id})"


class BotWebhook(models.Model):
    """Bot d'automatisation avec webhook et jeton dédié (V2.3)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="owned_bots",
    )
    bot_user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="bot_profile",
    )
    webhook_url = models.URLField(max_length=500, blank=True, default="")
    token_prefix = models.CharField(max_length=12)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_bot_webhook"
        verbose_name = "bot webhook"
        verbose_name_plural = "bots webhooks"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Bot({self.bot_user.display_name})"
