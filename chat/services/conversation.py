"""Services métier de gestion des conversations directes, contacts et sourdine."""

from datetime import timedelta
from uuid import UUID

from django.db import transaction
from django.db.models import Prefetch, QuerySet
from django.utils import timezone

from accounts.models import User
from chat.models import Conversation, ConversationParticipant
from core.enums import ConversationType
from core.exceptions import BlockedUserError, DomainError, NotFoundError
from moderation.services.blocking import is_blocked_between

MUTE_DURATIONS = {
    "8h": timedelta(hours=8),
    "1w": timedelta(weeks=1),
    "forever": timedelta(days=36500),
}


def _ordered_pair(user_a: User, user_b: User) -> tuple[User, User]:
    """Ordonne de façon déterministe une paire d'utilisateurs pour la contrainte unique."""
    return (user_a, user_b) if str(user_a.pk) < str(user_b.pk) else (user_b, user_a)


@transaction.atomic
def get_or_create_direct_conversation(user_a: User, user_b: User) -> Conversation:
    """Retourne la conversation 1-to-1 existante ou en crée une nouvelle."""
    if user_a.pk == user_b.pk:
        raise DomainError("Impossible de démarrer une conversation avec vous-même.", code="self_conversation")
    if is_blocked_between(user_a, user_b):
        raise BlockedUserError("Impossible de discuter avec cet utilisateur.")

    low, high = _ordered_pair(user_a, user_b)
    conversation, created = Conversation.objects.get_or_create(
        type=ConversationType.DIRECT,
        direct_user_low=low,
        direct_user_high=high,
        defaults={"created_by": user_a},
    )
    if created:
        ConversationParticipant.objects.bulk_create(
            [
                ConversationParticipant(conversation=conversation, user=low, role=None),
                ConversationParticipant(conversation=conversation, user=high, role=None),
            ]
        )
    else:
        # Réactive si l'un des participants avait quitté
        ConversationParticipant.objects.filter(conversation=conversation, user__in=[low, high]).update(left_at=None)
    return conversation


def list_user_conversations(user: User, *, conv_type: str | None = None) -> QuerySet[Conversation]:
    """Liste les conversations actives de `user`, optimisées contre N+1."""
    qs = Conversation.objects.for_user(user).select_related(
        "direct_user_low",
        "direct_user_high",
        "pinned_message",
        "pinned_message__sender",
    ).prefetch_related(
        Prefetch(
            "participants",
            queryset=ConversationParticipant.objects.filter(left_at__isnull=True).select_related("user"),
        )
    )
    if conv_type:
        qs = qs.filter(type=conv_type)
    return qs.order_by("-updated_at")


def get_user_conversation(user: User, conversation_id: UUID | str) -> Conversation:
    """Récupère une conversation uniquement si `user` en est participant actif (anti-IDOR)."""
    conversation = (
        Conversation.objects.for_user(user)
        .select_related("direct_user_low", "direct_user_high", "pinned_message")
        .filter(pk=conversation_id)
        .first()
    )
    if conversation is None:
        raise NotFoundError("Conversation introuvable.")
    return conversation


@transaction.atomic
def mute_conversation(user: User, conversation: Conversation, duration: str) -> ConversationParticipant:
    """Met une conversation en sourdine (8h, 1w, forever) ou la réactive (off)."""
    participant = ConversationParticipant.objects.filter(
        conversation=conversation,
        user=user,
        left_at__isnull=True,
    ).first()
    if participant is None:
        raise NotFoundError("Participation introuvable.")

    if duration == "off":
        participant.muted_until = None
    elif duration in MUTE_DURATIONS:
        participant.muted_until = timezone.now() + MUTE_DURATIONS[duration]
    else:
        raise DomainError("Durée de sourdine invalide (valeurs : 8h, 1w, forever, off).")

    participant.save(update_fields=["muted_until"])
    return participant


def get_contact_ids(user: User) -> set[UUID]:
    """Retourne les IDs des contacts (conversation directe ou groupe commun actif)."""
    conv_ids = Conversation.objects.for_user(user).filter(
        type__in=[ConversationType.DIRECT, ConversationType.GROUP]
    ).values_list("id", flat=True)
    return set(
        ConversationParticipant.objects.filter(
            conversation_id__in=conv_ids,
            left_at__isnull=True,
        )
        .exclude(user=user)
        .values_list("user_id", flat=True)
    )
