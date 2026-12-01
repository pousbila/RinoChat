"""Serializers DRF pour les utilisateurs bloqués."""

from rest_framework import serializers

from moderation.models import BlockedUser


class BlockedUserSerializer(serializers.ModelSerializer):
    """Sérialise un enregistrement de blocage avec les infos basiques du compte bloqué."""

    blocked_id = serializers.UUIDField(source="blocked.id", read_only=True)
    blocked_display_name = serializers.CharField(source="blocked.display_name", read_only=True)
    blocked_avatar_url = serializers.URLField(source="blocked.avatar_url", read_only=True)

    class Meta:
        model = BlockedUser
        fields = ["id", "blocked_id", "blocked_display_name", "blocked_avatar_url", "created_at"]
        read_only_fields = fields


class BlockUserInputSerializer(serializers.Serializer):
    """Valide l'identifiant de l'utilisateur à bloquer."""

    user_id = serializers.UUIDField()
