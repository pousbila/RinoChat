"""ChatConsumer — WebSocket temps réel sécurisé pour /ws/chat/<conversation_id>/."""

import json
import logging

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.utils import timezone

from chat.models import Conversation, ConversationParticipant
from chat.services.message import mark_messages_delivered, mark_messages_read, send_message
from core.exceptions import DomainError

logger = logging.getLogger(__name__)
MAX_WS_PAYLOAD_BYTES = 16 * 1024  # 16 Ko max par frame texte
ALLOWED_CLIENT_EVENTS = {"message.new", "message.delivered", "message.read", "typing.start", "typing.stop"}


class ChatConsumer(AsyncWebsocketConsumer):
    """Consumer WebSocket temps réel authentifié et restreint aux participants actifs."""

    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4001)
            return

        self.conversation_id = str(self.scope["url_route"]["kwargs"]["conversation_id"])
        is_member = await self._is_active_participant(self.conversation_id, user.pk)
        if not is_member:
            await self.close(code=4003)
            return

        self.group_name = f"chat_{self.conversation_id}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        if not text_data or len(text_data.encode("utf-8")) > MAX_WS_PAYLOAD_BYTES:
            await self.send_json_error("payload_too_large", "Message WebSocket trop volumineux.")
            return

        try:
            data = json.loads(text_data)
        except json.JSONDecodeError:
            await self.send_json_error("invalid_json", "Format JSON invalide.")
            return

        event_type = data.get("type")
        payload = data.get("payload") or {}
        user = self.scope["user"]

        if event_type not in ALLOWED_CLIENT_EVENTS:
            await self.send_json_error("unsupported_event", "Type d'événement non autorisé.")
            return

        still_member = await self._is_active_participant(self.conversation_id, user.pk)
        if not still_member:
            await self.close(code=4003)
            return

        if event_type == "message.new":
            try:
                await self._persist_message(self.conversation_id, user, payload.get("content", ""))
            except DomainError as exc:
                await self.send_json_error(exc.code, exc.message)
        elif event_type == "message.delivered":
            await self._mark_delivered(self.conversation_id, user)
        elif event_type == "message.read":
            await self._mark_read(self.conversation_id, user)
        elif event_type in {"typing.start", "typing.stop"}:
            await self.channel_layer.group_send(
                self.group_name,
                {
                    "type": "chat.event",
                    "event": {
                        "type": event_type,
                        "payload": {"display_name": user.display_name},
                        "timestamp": timezone.now().isoformat(),
                        "sender_id": str(user.id),
                    },
                },
            )

    async def chat_event(self, event):
        """Transmet l'événement JSON reçu du groupe Channels au client WebSocket."""
        await self.send(text_data=json.dumps(event["event"]))

    async def send_json_error(self, code: str, message: str):
        await self.send(
            text_data=json.dumps(
                {
                    "type": "error",
                    "payload": {"code": code, "message": message},
                    "timestamp": timezone.now().isoformat(),
                    "sender_id": None,
                }
            )
        )

    @database_sync_to_async
    def _is_active_participant(self, conversation_id: str, user_id) -> bool:
        return ConversationParticipant.objects.filter(
            conversation_id=conversation_id,
            user_id=user_id,
            left_at__isnull=True,
        ).exists()

    @database_sync_to_async
    def _persist_message(self, conversation_id: str, user, content: str):
        conversation = Conversation.objects.get(pk=conversation_id)
        return send_message(conversation, user, content=content)

    @database_sync_to_async
    def _mark_delivered(self, conversation_id: str, user):
        conversation = Conversation.objects.get(pk=conversation_id)
        return mark_messages_delivered(conversation, user)

    @database_sync_to_async
    def _mark_read(self, conversation_id: str, user):
        conversation = Conversation.objects.get(pk=conversation_id)
        return mark_messages_read(conversation, user)
