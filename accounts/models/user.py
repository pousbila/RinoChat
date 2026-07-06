"""
Modèle User custom de RinoChat.

Hérite de AbstractUser (Django) pour conserver les fonctionnalités standard
(password hashing, permissions, sessions) tout en ajoutant les champs métier
RinoChat.
"""

import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Utilisateur RinoChat identifié par email."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True)
    display_name = models.CharField(max_length=50)
    avatar_url = models.URLField(null=True, blank=True)
    bio = models.CharField(max_length=139, null=True, blank=True)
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
