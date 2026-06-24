"""
ASGI config — RinoChat
=======================
Point d'entrée ASGI de l'application. Gère deux types de protocoles :

  - HTTP  → vues Django classiques (templates, API REST)
  - WS    → WebSocket via Django Channels (chat temps réel)

Le serveur ASGI utilisé est Daphne (défini dans INSTALLED_APPS et CMD Docker).
En développement, `python manage.py runserver` utilise aussi ce fichier
car Daphne est installé en premier dans INSTALLED_APPS.

Architecture du routage :
  ProtocolTypeRouter
    ├── "http"      → get_asgi_application()  (Django standard)
    └── "websocket" → AuthMiddlewareStack
                         └── URLRouter
                                └── /ws/chat/<conversation_id>/  (ChatConsumer)
"""

import os

from channels.auth import AuthMiddlewareStack
from channels.routing import ProtocolTypeRouter, URLRouter
from django.core.asgi import get_asgi_application

# Définit le module de settings à utiliser si non spécifié.
# Surchargé par les variables d'environnement en production.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")

# Initialise l'application Django ASGI (charge les modèles, middleware HTTP, etc.)
# Doit être appelé AVANT tout import qui utilise les modèles Django.
django_asgi_app = get_asgi_application()

# Import différé obligatoire : les routes WebSocket importent les consumers
# qui eux-mêmes importent des modèles Django → Django doit être initialisé d'abord.
from config.routing import websocket_urlpatterns  # noqa: E402

application = ProtocolTypeRouter(
    {
        # Toutes les requêtes HTTP classiques → Django views, templates, API REST
        "http": django_asgi_app,

        # Connexions WebSocket → authentification via session Django
        # AuthMiddlewareStack lit le cookie de session et attache scope["user"].
        # Si la session est expirée ou invalide, scope["user"] = AnonymousUser.
        # Le consumer doit rejeter les connexions anonymes (voir chat/consumers.py).
        "websocket": AuthMiddlewareStack(URLRouter(websocket_urlpatterns)),
    }
)
