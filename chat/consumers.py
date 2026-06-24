"""
ChatConsumer — WebSocket consumer temps réel pour le chat RinoChat.

Gère les connexions WebSocket sur /ws/chat/<conversation_id>/.
Chaque connexion est associée à un groupe Channels nommé
"chat_<conversation_id>" pour le broadcast entre participants.

Événements entrants (client → serveur) :
  message.new    → envoyer un nouveau message
  typing.start   → signaler que l'utilisateur tape
  typing.stop    → signaler que l'utilisateur a arrêté de taper

Événements sortants (serveur → client) :
  message.new       → diffuser un nouveau message aux participants
  message.delivered → confirmer la livraison
  message.read      → confirmer la lecture
  typing.start      → diffuser l'indicateur de frappe
  typing.stop       → arrêter l'indicateur de frappe

Format JSON des messages (AGENT.md §6) :
  {
    "type": "message.new",
    "payload": { "id": "uuid", "content": "...", "sender_id": "uuid", "created_at": "ISO8601" },
    "timestamp": "ISO8601",
    "sender_id": "uuid"
  }

Implémentation complète : feature chat (sprint 2).
"""

from channels.generic.websocket import AsyncWebsocketConsumer


class ChatConsumer(AsyncWebsocketConsumer):
    """Consumer WebSocket minimal — squelette pour que Django démarre."""

    async def connect(self):
        """Accepte la connexion WebSocket. Implémentation complète à venir."""
        await self.accept()

    async def disconnect(self, close_code):
        """Ferme la connexion WebSocket proprement."""
        pass

    async def receive(self, text_data=None, bytes_data=None):
        """Reçoit un message du client WebSocket. Implémentation complète à venir."""
        pass
