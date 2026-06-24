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

# Les emails sont écrits dans la console au lieu d'être envoyés via SMTP.
# Pratique pour tester les flows d'inscription et reset de mot de passe
# sans configurer de serveur mail.
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
