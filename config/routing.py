"""
WebSocket URL routing — RinoChat
==================================
Agrège les patterns WebSocket de toutes les apps et les expose
à config/asgi.py via `websocket_urlpatterns`.

Scope V1 : WebSocket uniquement pour le chat (AGENT.md §6).
Tout le reste (statuts, notifications, présence globale) utilise
des requêtes HTTP classiques ou se greffe sur le canal chat actif.

Routes actives :
  /ws/chat/<conversation_id>/  → ChatConsumer (chat/consumers.py)

Pour ajouter une nouvelle route WebSocket (V2+) :
  1. Créer le consumer dans l'app concernée
  2. Ajouter la route dans app/routing.py
  3. Importer et inclure ici
"""

# On importe les patterns depuis chat/routing.py pour centraliser
# le routage WebSocket ici sans dupliquer les définitions.
from chat.routing import websocket_urlpatterns  # noqa: F401

__all__ = ["websocket_urlpatterns"]
