"""Test settings for RinoChat (pytest)."""

from .base import *  # noqa: F403

DEBUG = False

# SQLite en mémoire : plus rapide que PostgreSQL pour les tests unitaires.
# Aucune donnée persistée entre les runs.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

# MD5 à la place de PBKDF2 : accélère massivement la création d'utilisateurs en test.
# JAMAIS utiliser en production.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

# Les emails s'accumulent dans django.core.mail.outbox en test (inspecter dans les tests).
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

# Channel layer en mémoire : pas besoin de Redis pour les tests WebSocket.
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels.layers.InMemoryChannelLayer",
    },
}

# Les tâches Celery s'exécutent de manière synchrone dans le processus de test.
# Évite de lancer un worker séparé pour tester les tâches.
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True  # Propage les exceptions des tâches dans les tests

# Le rate limiting est testé par configuration, pas pendant les tests fonctionnels.
RATELIMIT_ENABLE = False
