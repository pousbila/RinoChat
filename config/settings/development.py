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

from .base import *  # noqa: F403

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
