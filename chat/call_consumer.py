"""Consumer WebSocket de signalisation WebRTC (appels 1-to-1, groupe, partage d'écran et Huddles)."""

import json

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.utils import timezone

from chat.models import ConversationParticipant

ALLOWED_SIGNAL_TYPES = {
    "call.offer",
    "call.answer",
    "call.ice",
    "call.hangup",
    "call.screen_share",
    "huddle.join",
    "huddle.leave",
}


class CallSignalingConsumer(AsyncWebsocketConsumer):
    """Relais sécurisé des signaux SDP/ICE WebRTC sur `/ws/call/<conversation_id>/`."""

    async def connect(self):
        self.user = self.scope.get("user")
        if not self.user or not self.user.is_authenticated:
            await self.close(code=4401)
            return

        self.conversation_id = str(self.scope["url_route"]["kwargs"]["conversation_id"])
        is_member = await self._is_participant(self.conversation_id, self.user.pk)
        if not is_member:
            await self.close(code=4403)
            return

        self.room_group_name = f"call_{self.conversation_id}"
        await self.channel_layer.group_add(self.room_group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "room_group_name"):
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    "type": "call.signal",
                    "event": {
                        "type": "call.hangup",
                        "payload": {"display_name": self.user.display_name},
                        "timestamp": timezone.now().isoformat(),
                        "sender_id": str(self.user.id),
                    },
                },
            )
            await self.channel_layer.group_discard(self.room_group_name, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        if not text_data:
            return
        try:
            data = json.loads(text_data)
        except json.JSONDecodeError:
            return

        event_type = data.get("type")
        payload = data.get("payload") or {}
        if event_type not in ALLOWED_SIGNAL_TYPES:
            return

        await self.channel_layer.group_send(
            self.room_group_name,
            {
                "type": "call.signal",
                "event": {
                    "type": event_type,
                    "payload": payload,
                    "timestamp": timezone.now().isoformat(),
                    "sender_id": str(self.user.id),
                },
            },
        )

    async def call_signal(self, event):
        # Ne renvoie pas les signaux SDP/ICE à l'expéditeur lui-même
        if event["event"].get("sender_id") == str(self.user.id):
            return
        await self.send(text_data=json.dumps(event["event"]))

    @database_sync_to_async
    def _is_participant(self, conversation_id: str, user_id) -> bool:
        return ConversationParticipant.objects.filter(
            conversation_id=conversation_id,
            user_id=user_id,
            left_at__isnull=True,
        ).exists()
