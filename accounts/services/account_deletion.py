"""Service métier de demande et finalisation de suppression de compte (PRD §2.5)."""

import logging
import uuid
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from accounts.models import User

logger = logging.getLogger(__name__)
ACCOUNT_DELETION_GRACE_DAYS = 30


@transaction.atomic
def request_account_deletion(user: User, password: str) -> User:
    """Planifie la suppression du compte après confirmation du mot de passe."""
    if not password or not user.check_password(password):
        raise ValidationError({"password": "Mot de passe incorrect."})

    user.deletion_requested_at = timezone.now()
    user.is_active = False
    user.is_online = False
    user.save(update_fields=["deletion_requested_at", "is_active", "is_online"])
    logger.info("Suppression de compte planifiée (user_id=%s)", user.pk)
    return user


@transaction.atomic
def finalize_due_account_deletions(grace_days: int = ACCOUNT_DELETION_GRACE_DAYS) -> int:
    """Anonymise définitivement les comptes dont le délai de grâce (30 j) est expiré."""
    cutoff = timezone.now() - timedelta(days=grace_days)
    due_users = User.objects.filter(
        deletion_requested_at__isnull=False,
        deletion_requested_at__lte=cutoff,
    ).exclude(display_name="Utilisateur supprimé")

    count = 0
    for user in due_users:
        anon_slug = uuid.uuid4().hex
        user.email = f"deleted_{anon_slug}@deleted.rinochat.local"
        user.username = f"deleted_{anon_slug}"
        user.first_name = ""
        user.last_name = ""
        user.display_name = "Utilisateur supprimé"
        user.bio = None
        user.avatar_url = None
        user.is_active = False
        user.is_online = False
        user.set_unusable_password()
        user.save()
        count += 1
        logger.info("Compte anonymisé définitivement (user_id=%s)", user.pk)

    return count
