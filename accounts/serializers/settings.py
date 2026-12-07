"""Serializer UserSettings V2 complet."""

from rest_framework import serializers

from accounts.models import UserSettings


class UserSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserSettings
        fields = [
            "theme",
            "language",
            "font_family",
            "read_receipts_enabled",
            "enter_to_send",
            "notify_direct",
            "notify_group",
            "notify_community",
            "notify_status_updates",
            "notify_sound",
            "notify_web_push",
            "notify_message_preview",
            "dnd_start",
            "dnd_end",
            "privacy_last_seen",
            "privacy_online",
            "privacy_avatar",
            "privacy_group_invite",
            "privacy_status_visibility",
            "privacy_calls",
            "privacy_forward_link",
            "default_disappearing_seconds",
            "chat_lock_enabled",
            "two_factor_enabled",
            "chat_wallpaper",
            "auto_download_media",
            "updated_at",
        ]
        read_only_fields = ["chat_lock_enabled", "two_factor_enabled", "updated_at"]


class AccountDeletionSerializer(serializers.Serializer):
    """Confirmation par mot de passe pour planifier la suppression de compte (30 jours)."""

    password = serializers.CharField(write_only=True, min_length=1)
