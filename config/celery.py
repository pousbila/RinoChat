"""
Celery application — RinoChat
================================
Initialise et configure l'instance Celery utilisée dans tout le projet.

Ce fichier est importé par config/__init__.py pour que Celery soit
disponible dès le démarrage de Django (nécessaire pour les signaux
et les tâches décorées avec @shared_task).

Tâches planifiées V1 (via django_celery_beat) :
  - expire_statuses          → toutes les heures (statuses/tasks.py)
  - cleanup_status_views     → quotidien        (statuses/tasks.py)
  - process_account_deletion → quotidien        (accounts/tasks.py)

Pour lancer les workers en développement :
  celery -A config worker --loglevel=info
  celery -A config beat   --loglevel=info
"""

import os

from celery import Celery

# Définit le module de settings Django à utiliser par les workers Celery.
# En production, cette variable est injectée par Docker/Railway.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")

# Création de l'instance Celery avec le nom du projet.
app = Celery("rinchat")

# Charge la configuration Celery depuis les settings Django.
# Le préfixe "CELERY" permet de distinguer les settings Celery des autres
# (ex. CELERY_BROKER_URL, CELERY_RESULT_BACKEND dans base.py).
app.config_from_object("django.conf:settings", namespace="CELERY")

# Découverte automatique des tâches dans tasks.py de chaque app installée.
# Évite d'importer manuellement chaque module de tâches.
# Cherche dans : accounts/tasks.py, statuses/tasks.py, etc.
app.autodiscover_tasks()
