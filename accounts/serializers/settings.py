"""Serializers DRF pour les paramètres utilisateur et la suppression de compte."""

from rest_framework import serializers

from accounts.models import UserSettings


class UserSettingsSerializer(serializers.ModelSerializer):
    """Sérialise les préférences notifications, confidentialité, thème et police."""

    class Meta:
        model = UserSettings
        fields = [
            "theme",
            "language",
            "read_receipts_enabled",
            "enter_to_send",
            "notify_direct",
            "notify_group",
            "notify_community",
            "notify_status_updates",
            "notify_sound",
            "notify_web_push",
            "privacy_last_seen",
            "privacy_online",
            "privacy_avatar",
            "privacy_group_invite",
            "privacy_status_visibility",
            "font_family",
            "updated_at",
        ]
        read_only_fields = ["updated_at"]


class AccountDeletionSerializer(serializers.Serializer):
    """Valide le mot de passe requis pour confirmer la suppression de compte."""

    password = serializers.CharField(write_only=True, style={"input_type": "password"})
