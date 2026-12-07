"""
Modèle User custom de RinoChat.

Hérite de AbstractUser (Django) pour conserver les fonctionnalités standard
(password hashing, permissions, sessions) tout en ajoutant les champs métier
RinoChat.
"""

import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models

from core.enums import AvailabilityStatus


class User(AbstractUser):
    """Utilisateur RinoChat identifié par email et identifiant public @handle."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True)
    handle = models.CharField(max_length=32, unique=True, null=True, blank=True)
    display_name = models.CharField(max_length=50)
    avatar_url = models.URLField(null=True, blank=True)
    bio = models.CharField(max_length=139, null=True, blank=True)
    availability_status = models.CharField(
        max_length=20,
        choices=AvailabilityStatus.choices,
        default=AvailabilityStatus.AVAILABLE,
    )
    status_message = models.CharField(max_length=80, null=True, blank=True)
    is_email_verified = models.BooleanField(default=False)
    last_seen_at = models.DateTimeField(null=True, blank=True)
    is_online = models.BooleanField(default=False)
    deletion_requested_at = models.DateTimeField(null=True, blank=True)
    login_failed_attempts = models.PositiveSmallIntegerField(default=0)
    login_locked_until = models.DateTimeField(null=True, blank=True)
    email_otp = models.CharField(max_length=6, null=True, blank=True)
    email_otp_expires_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "accounts_user"
        verbose_name = "utilisateur"
        verbose_name_plural = "utilisateurs"

    def __str__(self):
        return self.display_name or self.email or self.username

    @property
    def initials(self) -> str:
        """Retourne les initiales (prénom + nom) pour l'avatar par défaut."""
        source = (self.display_name or f"{self.first_name} {self.last_name}").strip()
        parts = [part for part in source.split() if part]
        if len(parts) >= 2:
            return f"{parts[0][0]}{parts[-1][0]}".upper()
        if len(parts) == 1:
            return parts[0][0].upper()
        fallback = (self.email or self.username or "?").strip()
        return fallback[0].upper() if fallback else "?"
