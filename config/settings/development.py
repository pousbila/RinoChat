"""
Development settings — RinoChat
=================================
Surcharge base.py pour le développement local.

Différences avec la production :
  - DEBUG=True : pages d'erreur détaillées, rechargement automatique
  - Emails affichés dans le terminal (pas vraiment envoyés)
  - ALLOWED_HOSTS permissif (localhost uniquement)

Usage :
  export DJANGO_SETTINGS_MODULE=config.settings.development
  python manage.py runserver
"""

import os

# Forcer le polling Watchfiles en développement sous Docker/Windows.
# Cela protège si le conteneur est démarré sans l'environnement compose
# ou si Docker Desktop ne transmet pas correctement les événements.
os.environ.setdefault("WATCHFILES_FORCE_POLLING", "true")
os.environ.setdefault("WATCHFILES_POLL_DELAY_MS", "50")

from .base import *  # noqa: F403

# django-watchfiles remplace le StatReloader par défaut de Django par un
# WatchfilesReloader basé sur Rust, beaucoup plus réactif. Combiné avec
# WATCHFILES_FORCE_POLLING=true (défini dans docker-compose.override.yml),
# cela résout le problème de hot reload sous Windows/Docker/WSL2 où les
# événements inotify ne traversent pas les volumes montés.
INSTALLED_APPS = ["django_watchfiles"] + INSTALLED_APPS  # noqa: F405

# Active le mode debug : affiche les tracebacks complets dans le navigateur.
# Ne jamais mettre True en production (fuite d'informations sensibles).
DEBUG = True

# En développement, on limite aux hôtes locaux.
# La valeur dans base.py est déjà "localhost,127.0.0.1" par défaut,
# mais on la redéfinit explicitement ici pour la clarté.
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]

# En développement, utilise le backend fichier pour écrire les emails dans media/emails/emails.log
# Cela permet de lire facilement les codes OTP sans configurer SMTP
EMAIL_BACKEND = "django.core.mail.backends.filebased.EmailBackend"
EMAIL_FILE_PATH = BASE_DIR / "media" / "emails"

# Forcer Django à surveiller les fichiers de templates pour le hot reload
# Cela est nécessaire pour que les modifications de templates soient détectées
TEMPLATES[0]["OPTIONS"]["debug"] = True
