"""Production settings for RinoChat."""

import os

from .base import *  # noqa: F403

DEBUG = False

# En production, ALLOWED_HOSTS doit être défini explicitement dans .env.
# Ex : ALLOWED_HOSTS=rinochat.app,www.rinochat.app
ALLOWED_HOSTS = [
    h.strip() for h in os.getenv("ALLOWED_HOSTS", "").split(",") if h.strip()
]

# Sécurité HTTPS — obligatoire en production (PRD §4.8)
SECURE_SSL_REDIRECT = os.getenv("SECURE_SSL_REDIRECT", "True").lower() in ("true", "1", "yes")
SESSION_COOKIE_SECURE = True   # Cookie de session uniquement sur HTTPS
CSRF_COOKIE_SECURE = True      # Cookie CSRF uniquement sur HTTPS
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True

# SMTP réel en production — les credentials sont dans .env
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
