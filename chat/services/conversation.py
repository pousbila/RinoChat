"""Services métier de gestion des conversations directes, contacts et sourdine."""

from datetime import timedelta
from uuid import UUID

from django.db import transaction
from django.db.models import BooleanField, Count, Exists, OuterRef, Prefetch, QuerySet, Value
from django.utils import timezone

from accounts.models import User
from chat.models import Conversation, ConversationParticipant, Message
from core.enums import ConversationType, MessageStatus
from core.exceptions import BlockedUserError, DomainError, NotFoundError
from moderation.services.blocking import get_blocked_user_ids, is_blocked_between

MAX_PINNED_CONVERSATIONS = 5
MAX_DRAFT_LENGTH = 4096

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


@transaction.atomic
def get_or_create_saved_messages(user: User) -> Conversation:
    """Retourne (ou crée) l'espace personnel « Messages enregistrés » (chat avec soi-même)."""
    existing = Conversation.objects.for_user(user).filter(type=ConversationType.SAVED).first()
    if existing:
        return existing

    conversation = Conversation.objects.create(
        type=ConversationType.SAVED,
        name="Messages enregistrés",
        created_by=user,
    )
    ConversationParticipant.objects.create(
        conversation=conversation,
        user=user,
        role=None,
    )
    return conversation


def list_user_conversations(
    user: User,
    *,
    conv_type: str | None = None,
    archived: bool | None = False,
    folder: str | None = None,
) -> QuerySet[Conversation]:
    """Liste les conversations actives de `user`, épinglées en tête, filtrables par archive/dossier."""
    part_filter = ConversationParticipant.objects.filter(
        conversation_id=OuterRef("pk"),
        user=user,
        left_at__isnull=True,
    )
    qs = Conversation.objects.for_user(user).select_related(
        "direct_user_low",
        "direct_user_high",
        "direct_user_low__settings",
        "direct_user_high__settings",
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
    if archived is True:
        qs = qs.filter(participants__user=user, participants__left_at__isnull=True, participants__is_archived=True)
    elif archived is False:
        qs = qs.filter(participants__user=user, participants__left_at__isnull=True, participants__is_archived=False)
    if folder is not None and folder.strip():
        qs = qs.filter(participants__user=user, participants__left_at__isnull=True, participants__folder__iexact=folder.strip())

    qs = qs.annotate(
        user_is_pinned=Exists(part_filter.filter(is_pinned=True)),
    )
    return qs.distinct().order_by("-user_is_pinned", "-updated_at")


def _get_active_participant(user: User, conversation: Conversation) -> ConversationParticipant:
    participant = ConversationParticipant.objects.filter(
        conversation=conversation,
        user=user,
        left_at__isnull=True,
    ).first()
    if participant is None:
        raise NotFoundError("Participation introuvable.")
    return participant


@transaction.atomic
def toggle_pin_conversation(user: User, conversation: Conversation) -> ConversationParticipant:
    """Épingle ou désépingle une conversation en haut de la liste (maximum 5 épinglées)."""
    participant = _get_active_participant(user, conversation)
    if not participant.is_pinned:
        pinned_count = ConversationParticipant.objects.filter(
            user=user,
            left_at__isnull=True,
            is_pinned=True,
        ).count()
        if pinned_count >= MAX_PINNED_CONVERSATIONS:
            raise DomainError(
                f"Vous ne pouvez pas épingler plus de {MAX_PINNED_CONVERSATIONS} conversations.",
                code="max_pinned_reached",
            )
    participant.is_pinned = not participant.is_pinned
    participant.save(update_fields=["is_pinned"])
    return participant


@transaction.atomic
def toggle_archive_conversation(user: User, conversation: Conversation) -> ConversationParticipant:
    """Archive ou désarchive une conversation (désépingle automatiquement si archivée)."""
    participant = _get_active_participant(user, conversation)
    participant.is_archived = not participant.is_archived
    if participant.is_archived and participant.is_pinned:
        participant.is_pinned = False
    participant.save(update_fields=["is_archived", "is_pinned"])
    return participant


@transaction.atomic
def toggle_mark_unread(user: User, conversation: Conversation, *, unread: bool | None = None) -> ConversationParticipant:
    """Marque manuellement une conversation comme non lue (ou lue)."""
    participant = _get_active_participant(user, conversation)
    participant.marked_unread = (not participant.marked_unread) if unread is None else bool(unread)
    participant.save(update_fields=["marked_unread"])
    return participant


@transaction.atomic
def save_draft(user: User, conversation: Conversation, text: str) -> ConversationParticipant:
    """Sauvegarde le brouillon synchronisé d'une conversation."""
    participant = _get_active_participant(user, conversation)
    participant.draft_text = (text or "")[:MAX_DRAFT_LENGTH]
    participant.save(update_fields=["draft_text"])
    return participant


@transaction.atomic
def set_conversation_folder(user: User, conversation: Conversation, folder_name: str) -> ConversationParticipant:
    """Assigne une conversation à un dossier personnalisé (vide pour retirer du dossier)."""
    participant = _get_active_participant(user, conversation)
    cleaned = (folder_name or "").strip()
    if len(cleaned) > 32:
        raise DomainError("Le nom du dossier ne peut pas dépasser 32 caractères.")
    participant.folder = cleaned
    participant.save(update_fields=["folder"])
    return participant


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


def get_unread_counts(user: User) -> dict:
    """Calcule en une seule requête agrégée les messages non lus par conversation et au total."""
    user_convs = Conversation.objects.for_user(user)
    rows = (
        Message.objects.filter(
            conversation__in=user_convs,
            status__in=[MessageStatus.SENT, MessageStatus.DELIVERED],
        )
        .exclude(sender=user)
        .values("conversation_id", "conversation__type")
        .annotate(cnt=Count("id"))
    )

    per_conversation: dict[UUID, int] = {}
    total_unread = 0
    direct_unread = 0
    groups_unread = 0
    communities_unread = 0

    for row in rows:
        cid = row["conversation_id"]
        cnt = row["cnt"]
        ctype = row["conversation__type"]
        per_conversation[cid] = cnt
        total_unread += cnt
        if ctype == ConversationType.DIRECT:
            direct_unread += cnt
        elif ctype == ConversationType.GROUP:
            groups_unread += cnt
        elif ctype == ConversationType.COMMUNITY:
            communities_unread += cnt

    # Inclut les conversations marquées manuellement comme non lues
    manual_rows = ConversationParticipant.objects.filter(
        user=user,
        left_at__isnull=True,
        is_archived=False,
        marked_unread=True,
    ).values_list("conversation_id", "conversation__type")
    for cid, ctype in manual_rows:
        if cid not in per_conversation:
            per_conversation[cid] = 1
            total_unread += 1
            if ctype == ConversationType.DIRECT:
                direct_unread += 1
            elif ctype == ConversationType.GROUP:
                groups_unread += 1
            elif ctype == ConversationType.COMMUNITY:
                communities_unread += 1

    return {
        "per_conversation": per_conversation,
        "total_unread": total_unread,
        "direct_unread": direct_unread,
        "groups_unread": groups_unread,
        "communities_unread": communities_unread,
    }


def suggest_contacts_for_user(user: User, *, limit: int = 12) -> list[dict]:
    """Suggère des contacts pertinents basés sur le graphe social (scalable, sans scan global).

    Priorité par score :
      1. Membres de groupes privés communs (+3)
      2. Membres de communautés communes (+2)
      3. Contacts de 2e degré / amis d'amis (+2)
      4. Contacts directs existants (+1)
    Exclut l'utilisateur courant et tous les utilisateurs bloqués.
    """
    excluded_ids = get_blocked_user_ids(user) | {user.pk}
    scores: dict[UUID, int] = {}
    reasons: dict[UUID, str] = {}

    def _add(uid: UUID, weight: int, reason: str) -> None:
        if uid in excluded_ids:
            return
        scores[uid] = scores.get(uid, 0) + weight
        if uid not in reasons:
            reasons[uid] = reason

    # 1. Membres de groupes privés communs
    group_conv_ids = list(
        Conversation.objects.for_user(user)
        .filter(type=ConversationType.GROUP)
        .values_list("id", flat=True)[:50]
    )
    if group_conv_ids:
        for uid in (
            ConversationParticipant.objects.filter(conversation_id__in=group_conv_ids, left_at__isnull=True)
            .exclude(user_id__in=excluded_ids)
            .values_list("user_id", flat=True)
            .distinct()[:100]
        ):
            _add(uid, 3, "Groupe commun")

    # 2. Membres de communautés communes
    comm_conv_ids = list(
        Conversation.objects.for_user(user)
        .filter(type=ConversationType.COMMUNITY)
        .values_list("id", flat=True)[:50]
    )
    if comm_conv_ids:
        for uid in (
            ConversationParticipant.objects.filter(conversation_id__in=comm_conv_ids, left_at__isnull=True)
            .exclude(user_id__in=excluded_ids)
            .values_list("user_id", flat=True)
            .distinct()[:100]
        ):
            _add(uid, 2, "Communauté commune")

    # 3. Contacts directs existants + 2e degré (amis d'amis)
    direct_conv_ids = list(
        Conversation.objects.for_user(user)
        .filter(type=ConversationType.DIRECT)
        .values_list("id", flat=True)[:100]
    )
    direct_peer_ids = set(
        ConversationParticipant.objects.filter(conversation_id__in=direct_conv_ids, left_at__isnull=True)
        .exclude(user_id__in=excluded_ids)
        .values_list("user_id", flat=True)
    )
    if direct_peer_ids:
        second_degree_convs = ConversationParticipant.objects.filter(
            user_id__in=direct_peer_ids,
            left_at__isnull=True,
            conversation__type=ConversationType.DIRECT,
        ).values_list("conversation_id", flat=True)[:150]
        for uid in (
            ConversationParticipant.objects.filter(conversation_id__in=second_degree_convs, left_at__isnull=True)
            .exclude(user_id__in=excluded_ids | direct_peer_ids)
            .values_list("user_id", flat=True)
            .distinct()[:100]
        ):
            _add(uid, 2, "Contact en commun")

    for uid in direct_peer_ids:
        _add(uid, 1, "Contact direct")

    if not scores:
        return []

    ranked_ids = [uid for uid, _ in sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:limit]]
    users_by_id = User.objects.filter(pk__in=ranked_ids, is_active=True, is_email_verified=True).in_bulk()
    return [
        {"user": users_by_id[uid], "reason": reasons[uid]}
        for uid in ranked_ids
        if uid in users_by_id
    ]
