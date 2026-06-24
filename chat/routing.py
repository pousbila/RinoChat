"""
WebSocket URL routing — app chat.

Définit les routes WebSocket consommées par Django Channels.
Importé par config/routing.py qui les expose à config/asgi.py.

Route V1 :
  /ws/chat/<conversation_id>/  → ChatConsumer

<conversation_id> est un UUID : garantit l'unicité et évite
l'énumération de conversations (sécurité).
"""

from django.urls import path

from .consumers import ChatConsumer

# Liste des routes WebSocket de l'app chat.
# Nommée websocket_urlpatterns par convention Django Channels.
websocket_urlpatterns = [
    path("ws/chat/<uuid:conversation_id>/", ChatConsumer.as_asgi()),
]
