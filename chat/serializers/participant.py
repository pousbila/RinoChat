"""Serializers DRF pour les participants d'une conversation."""

from rest_framework import serializers

from chat.models import ConversationParticipant


class ParticipantSerializer(serializers.ModelSerializer):
    """Sérialise un participant actif avec ses informations publiques."""

    user_id = serializers.UUIDField(source="user.id", read_only=True)
    display_name = serializers.CharField(source="user.display_name", read_only=True)
    initials = serializers.CharField(source="user.initials", read_only=True)
    avatar_url = serializers.URLField(source="user.avatar_url", read_only=True)
    is_online = serializers.BooleanField(source="user.is_online", read_only=True)

    class Meta:
        model = ConversationParticipant
        fields = ["id", "user_id", "display_name", "initials", "avatar_url", "is_online", "role", "muted_until", "joined_at"]
        read_only_fields = fields
