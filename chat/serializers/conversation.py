"""Serializers DRF pour les conversations (liste et détail)."""

from rest_framework import serializers

from chat.models import Conversation
from chat.serializers.message import MessageSerializer
from chat.serializers.participant import ParticipantSerializer
from core.enums import ConversationType


class ConversationListSerializer(serializers.ModelSerializer):
    """Vue synthétique d'une conversation dans la liste."""

    display_title = serializers.SerializerMethodField()
    participants = ParticipantSerializer(many=True, read_only=True)
    last_message = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = [
            "id",
            "type",
            "name",
            "display_title",
            "avatar_url",
            "participants",
            "last_message",
            "updated_at",
        ]

    def get_display_title(self, obj: Conversation) -> str:
        if obj.type != ConversationType.DIRECT:
            return obj.name or "Groupe"
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if user and obj.direct_user_low_id == user.pk and obj.direct_user_high:
            return obj.direct_user_high.display_name
        if user and obj.direct_user_high_id == user.pk and obj.direct_user_low:
            return obj.direct_user_low.display_name
        return obj.name or "Conversation"

    def get_last_message(self, obj: Conversation):
        msg = obj.messages.select_related("sender").order_by("-created_at").first()
        return MessageSerializer(msg).data if msg else None


class ConversationDetailSerializer(ConversationListSerializer):
    """Vue détaillée incluant le message épinglé."""

    pinned_message = MessageSerializer(read_only=True)

    class Meta(ConversationListSerializer.Meta):
        fields = ConversationListSerializer.Meta.fields + ["pinned_message", "created_at"]


class DirectConversationCreateSerializer(serializers.Serializer):
    """Valide l'identifiant ou l'email du destinataire pour ouvrir un chat 1-to-1."""

    recipient_id = serializers.UUIDField(required=False)
    recipient_email = serializers.EmailField(required=False)

    def validate(self, attrs):
        if not attrs.get("recipient_id") and not attrs.get("recipient_email"):
            raise serializers.ValidationError("Veuillez fournir recipient_id ou recipient_email.")
        return attrs


class MuteConversationSerializer(serializers.Serializer):
    """Valide la durée de mise en sourdine."""

    duration = serializers.ChoiceField(choices=["8h", "1w", "forever", "off"])
