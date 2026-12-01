"""Serializers DRF pour les messages."""

from rest_framework import serializers

from chat.models import Message


class MessageSerializer(serializers.ModelSerializer):
    """Sérialise un message avec métadonnées expéditeur et pièce jointe."""

    sender_id = serializers.UUIDField(source="sender.id", read_only=True)
    sender_name = serializers.CharField(source="sender.display_name", read_only=True)
    sender_initials = serializers.CharField(source="sender.initials", read_only=True)

    class Meta:
        model = Message
        fields = [
            "id",
            "conversation_id",
            "sender_id",
            "sender_name",
            "sender_initials",
            "content",
            "attachment_url",
            "attachment_mime",
            "attachment_name",
            "attachment_size_bytes",
            "status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class MessageCreateSerializer(serializers.Serializer):
    """Validation de format pour l'envoi d'un message texte ou fichier."""

    content = serializers.CharField(max_length=4096, required=False, allow_blank=True)
    attachment = serializers.FileField(required=False)
