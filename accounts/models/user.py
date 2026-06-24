"""
Modèle User custom de RinoChat.

Hérite de AbstractUser (Django) pour conserver toutes les fonctionnalités
d'authentification standard (password hashing, permissions, sessions)
tout en ajoutant les champs spécifiques au projet.

Différences avec le User Django par défaut :
- Clé primaire UUID (au lieu d'un entier auto-incrémenté)
- Champs profil : display_name, avatar_url, bio
- Champs présence : is_online, last_seen_at (mis à jour par LastSeenMiddleware)
- Champ lifecycle : deletion_requested_at (suppression différée via Celery)
- is_email_verified : le compte n'est pleinement actif qu'après validation email

AUTH_USER_MODEL = 'accounts.User' dans config/settings/base.py.
"""

import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Utilisateur RinoChat — identifié par email, pas par username."""

    # UUID comme clé primaire : évite l'énumération d'IDs séquentiels
    # et facilite la fusion de bases de données si nécessaire.
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    # Nom affiché dans l'interface (2-50 caractères selon PRD §2.5)
    display_name = models.CharField(max_length=50)

    # URL de l'avatar uploadé (stocké dans media/avatars/ via core/storage)
    avatar_url = models.URLField(null=True, blank=True)

    # Bio courte affichée sous le nom dans le profil (max 139 caractères — PRD §2.5)
    bio = models.CharField(max_length=139, null=True, blank=True)

    # Le compte n'est pleinement actif qu'après validation du lien email (PRD §2.1)
    is_email_verified = models.BooleanField(default=False)

    # Mis à jour par core/middleware/last_seen.py à chaque requête HTTP authentifiée.
    # Utilisé pour afficher "dernière connexion" selon les paramètres de confidentialité.
    last_seen_at = models.DateTimeField(null=True, blank=True)

    # Mis à jour par le ChatConsumer WebSocket (connect/disconnect).
    # Utilisé pour l'indicateur de présence en temps réel.
    is_online = models.BooleanField(default=False)

    # Renseigné quand l'utilisateur demande la suppression de son compte (PRD §2.5).
    # La tâche Celery process_account_deletion finalise la suppression après 30 jours.
    deletion_requested_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "accounts_user"
        verbose_name = "utilisateur"
        verbose_name_plural = "utilisateurs"

    def __str__(self):
        # Affiche le nom d'affichage ou le username en fallback (admin Django)
        return self.display_name or self.username
