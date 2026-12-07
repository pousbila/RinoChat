"""Serializers DRF pour le profil utilisateur (avec @handle et disponibilité)."""

from rest_framework import serializers

from accounts.models import User
from core.enums import AvailabilityStatus


class ProfileSerializer(serializers.ModelSerializer):
    """Représentation complète du profil utilisateur connecté."""

    initials = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "handle",
            "display_name",
            "initials",
            "avatar_url",
            "bio",
            "availability_status",
            "status_message",
            "is_online",
            "last_seen_at",
        ]
        read_only_fields = ["id", "email", "initials", "is_online", "last_seen_at"]


class ProfileUpdateSerializer(serializers.Serializer):
    """Validation de format pour la mise à jour du profil."""

    display_name = serializers.CharField(min_length=2, max_length=50, required=False)
    handle = serializers.CharField(max_length=33, allow_blank=True, required=False)
    bio = serializers.CharField(max_length=139, allow_blank=True, required=False)
    availability_status = serializers.ChoiceField(choices=AvailabilityStatus.choices, required=False)
    status_message = serializers.CharField(max_length=80, allow_blank=True, required=False)
    avatar = serializers.FileField(required=False)
    avatar_url = serializers.URLField(allow_blank=True, required=False)
