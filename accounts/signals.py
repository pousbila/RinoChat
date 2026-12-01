"""Signaux Django de l'app accounts."""

from django.db.models.signals import post_save
from django.dispatch import receiver

from accounts.models import User, UserSettings


@receiver(post_save, sender=User)
def ensure_user_settings_created(sender, instance: User, created: bool, **kwargs) -> None:
    """Crée automatiquement les paramètres par défaut pour chaque nouvel utilisateur."""
    if created:
        UserSettings.objects.get_or_create(user=instance)
