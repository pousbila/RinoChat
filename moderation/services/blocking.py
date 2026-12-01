"""Services métier de blocage cross-domaines (PRD §2.5 / SCHEMA.md)."""

import logging
from uuid import UUID

from django.db import transaction
from django.db.models import Q, QuerySet

from accounts.models import User
from core.exceptions import DomainError
from moderation.models import BlockedUser

logger = logging.getLogger(__name__)


@transaction.atomic
def block_user(blocker: User, target: User) -> BlockedUser:
    """Bloque un utilisateur (idempotent, interdit l'auto-blocage)."""
    if blocker.pk == target.pk:
        raise DomainError("Vous ne pouvez pas vous bloquer vous-même.", code="self_block_forbidden")

    block, created = BlockedUser.objects.get_or_create(blocker=blocker, blocked=target)
    if created:
        logger.info("Blocage créé (blocker_id=%s, blocked_id=%s)", blocker.pk, target.pk)
    return block


@transaction.atomic
def unblock_user(blocker: User, target: User) -> bool:
    """Débloque un utilisateur préalablement bloqué. Retourne True si supprimé."""
    deleted, _ = BlockedUser.objects.filter(blocker=blocker, blocked=target).delete()
    if deleted:
        logger.info("Blocage levé (blocker_id=%s, blocked_id=%s)", blocker.pk, target.pk)
    return bool(deleted)


def is_blocked_between(user_a: User, user_b: User) -> bool:
    """Indique si un blocage existe dans un sens ou dans l'autre entre deux utilisateurs."""
    if user_a.pk == user_b.pk:
        return False
    return BlockedUser.objects.filter(
        Q(blocker=user_a, blocked=user_b) | Q(blocker=user_b, blocked=user_a)
    ).exists()


def get_blocked_user_ids(user: User) -> set[UUID]:
    """Retourne les IDs de tous les utilisateurs ayant un blocage mutuel avec `user`."""
    pairs = BlockedUser.objects.filter(Q(blocker=user) | Q(blocked=user)).values_list("blocker_id", "blocked_id")
    blocked_ids: set[UUID] = set()
    for blocker_id, blocked_id in pairs:
        blocked_ids.add(blocked_id if blocker_id == user.pk else blocker_id)
    return blocked_ids


def list_blocked_users(user: User) -> QuerySet[BlockedUser]:
    """Liste les utilisateurs bloqués par `user` avec select_related optimisé."""
    return BlockedUser.objects.filter(blocker=user).select_related("blocked").order_by("-created_at")
