"""Modèle UserSettings — préférences de notifications, confidentialité, thème et police."""

import uuid

from django.conf import settings
from django.db import models

from core.enums import (
    AutoDownloadMode,
    FontFamily,
    GroupInvitePrivacy,
    LanguageChoice,
    NotifyCommunityMode,
    NotifyMode,
    PrivacyLevel,
    StatusVisibility,
    ThemeMode,
)


class UserSettings(models.Model):
    """Préférences individuelles 1-to-1 associées à un utilisateur (SCHEMA.md / PRD §2.5)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="settings",
    )
    theme = models.CharField(max_length=10, choices=ThemeMode.choices, default=ThemeMode.LIGHT)
    notify_direct = models.CharField(max_length=16, choices=NotifyMode.choices, default=NotifyMode.ALL)
    notify_group = models.CharField(max_length=16, choices=NotifyMode.choices, default=NotifyMode.ALL)
    notify_community = models.CharField(
        max_length=16, choices=NotifyCommunityMode.choices, default=NotifyCommunityMode.ALL
    )
    notify_status_updates = models.BooleanField(default=True)
    notify_sound = models.BooleanField(default=True)
    notify_web_push = models.BooleanField(default=False)

    privacy_last_seen = models.CharField(
        max_length=16, choices=PrivacyLevel.choices, default=PrivacyLevel.CONTACTS
    )
    privacy_online = models.CharField(
        max_length=16, choices=PrivacyLevel.choices, default=PrivacyLevel.CONTACTS
    )
    privacy_avatar = models.CharField(
        max_length=16, choices=PrivacyLevel.choices, default=PrivacyLevel.EVERYONE
    )
    privacy_group_invite = models.CharField(
        max_length=16, choices=GroupInvitePrivacy.choices, default=GroupInvitePrivacy.CONTACTS
    )
    privacy_status_visibility = models.CharField(
        max_length=16, choices=StatusVisibility.choices, default=StatusVisibility.CONTACTS
    )
    font_family = models.CharField(
        max_length=20, choices=FontFamily.choices, default=FontFamily.INTER
    )
    language = models.CharField(
        max_length=10, choices=LanguageChoice.choices, default=LanguageChoice.FR
    )
    read_receipts_enabled = models.BooleanField(default=True)
    enter_to_send = models.BooleanField(default=True)
    privacy_calls = models.CharField(
        max_length=16, choices=PrivacyLevel.choices, default=PrivacyLevel.CONTACTS
    )
    privacy_forward_link = models.CharField(
        max_length=16, choices=PrivacyLevel.choices, default=PrivacyLevel.EVERYONE
    )
    default_disappearing_seconds = models.PositiveIntegerField(default=0)
    chat_lock_enabled = models.BooleanField(default=False)
    chat_lock_pin_hash = models.CharField(max_length=128, null=True, blank=True)
    two_factor_enabled = models.BooleanField(default=False)
    dnd_start = models.TimeField(null=True, blank=True)
    dnd_end = models.TimeField(null=True, blank=True)
    notify_message_preview = models.BooleanField(default=True)
    chat_wallpaper = models.CharField(max_length=32, default="default")
    auto_download_media = models.CharField(
        max_length=16, choices=AutoDownloadMode.choices, default=AutoDownloadMode.ALWAYS
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "accounts_user_settings"
        verbose_name = "paramètres utilisateur"
        verbose_name_plural = "paramètres utilisateurs"

    def __str__(self):
        return f"Settings({self.user_id})"
