"""Serializers DRF pour le profil utilisateur."""

from rest_framework import serializers

from accounts.models import User


class ProfileSerializer(serializers.ModelSerializer):
    """Représentation complète du profil utilisateur connecté."""

    initials = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "display_name",
            "initials",
            "avatar_url",
            "bio",
            "is_online",
            "last_seen_at",
        ]
        read_only_fields = ["id", "email", "initials", "is_online", "last_seen_at"]


class ProfileUpdateSerializer(serializers.Serializer):
    """Validation de format pour la mise à jour du profil."""

    display_name = serializers.CharField(min_length=2, max_length=50, required=False)
    bio = serializers.CharField(max_length=139, allow_blank=True, required=False)
    avatar = serializers.FileField(required=False)
    avatar_url = serializers.URLField(allow_blank=True, required=False)
