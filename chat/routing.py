"""Routage WebSocket de l'app chat (messagerie temps réel + signalisation WebRTC V2.2)."""

from django.urls import re_path

from chat.call_consumer import CallSignalingConsumer
from chat.consumers import ChatConsumer

websocket_urlpatterns = [
    re_path(r"^ws/chat/(?P<conversation_id>[0-9a-f-]+)/$", ChatConsumer.as_asgi()),
    re_path(r"^ws/call/(?P<conversation_id>[0-9a-f-]+)/$", CallSignalingConsumer.as_asgi()),
]
