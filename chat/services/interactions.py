"""Services V2.1 : réactions, édition, suppression, transfert, favoris, rappels, vue unique, sondages, galerie & recherche avancée."""

from datetime import datetime, timedelta
from typing import Any

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from accounts.models import User
from chat.models import (
    Conversation,
    ConversationParticipant,
    Message,
    MessageHiddenForUser,
    MessageReaction,
    MessageReminder,
    Poll,
    PollOption,
    PollVote,
    StarredMessage,
)
from chat.services.message import _broadcast_event, send_message
from core.enums import ParticipantRole
from core.exceptions import DomainError, PermissionDeniedError

EDIT_WINDOW_MINUTES = 15
ALLOWED_DISAPPEARING_SECONDS = {0, 86400, 604800, 7776000}


def _assert_participant(conversation_id, user: User) -> ConversationParticipant:
    part = ConversationParticipant.objects.filter(
        conversation_id=conversation_id,
        user=user,
        left_at__isnull=True,
    ).select_related("conversation").first()
    if part is None:
        raise PermissionDeniedError("Accès refusé à cette conversation.")
    return part


def _get_accessible_message(message_id, user: User) -> Message:
    msg = Message.objects.select_related("conversation", "sender").filter(pk=message_id).first()
    if msg is None:
        raise DomainError("Message introuvable.", code="message_not_found")
    _assert_participant(msg.conversation_id, user)
    return msg


# ── Réactions emoji ──────────────────────────────────────────────────────────

@transaction.atomic
def toggle_reaction(user: User, message_id, emoji: str) -> dict[str, Any]:
    """Ajoute ou retire une réaction emoji d'un participant sur un message."""
    cleaned = (emoji or "").strip()
    if not cleaned or len(cleaned) > 16:
        raise DomainError("Emoji de réaction invalide.")
    msg = _get_accessible_message(message_id, user)
    existing = MessageReaction.objects.filter(message=msg, user=user, emoji=cleaned).first()
    if existing:
        existing.delete()
        added = False
    else:
        MessageReaction.objects.create(message=msg, user=user, emoji=cleaned)
        added = True

    summary = list(
        MessageReaction.objects.filter(message=msg)
        .values("emoji")
        .annotate(count=Count("id"))
        .order_by("-count", "emoji")
    )
    payload = {
        "message_id": str(msg.id),
        "emoji": cleaned,
        "added": added,
        "reactions": summary,
    }
    conv_id = str(msg.conversation_id)
    uid = str(user.id)
    transaction.on_commit(lambda: _broadcast_event(conv_id, "message.reaction", payload, uid))
    return payload


# ── Édition (fenêtre 15 min) & Suppression ───────────────────────────────────

@transaction.atomic
def edit_message(user: User, message_id, new_content: str) -> Message:
    """Modifie un message envoyé par `user` dans la fenêtre autorisée de 15 minutes."""
    msg = _get_accessible_message(message_id, user)
    if msg.sender_id != user.pk:
        raise PermissionDeniedError("Seul l'auteur peut modifier ce message.")
    if msg.deleted_for_everyone_at is not None:
        raise DomainError("Impossible de modifier un message supprimé.")
    if timezone.now() - msg.created_at > timedelta(minutes=EDIT_WINDOW_MINUTES):
        raise DomainError("La fenêtre d'édition (15 minutes) est expirée.", code="edit_window_expired")

    cleaned = (new_content or "").strip()
    if not cleaned:
        raise DomainError("Le nouveau contenu ne peut pas être vide.")
    if len(cleaned) > 4096:
        raise DomainError("Le message dépasse la limite de 4096 caractères.")

    msg.content = cleaned
    msg.edited_at = timezone.now()
    msg.save(update_fields=["content", "edited_at", "updated_at"])

    payload = {"message_id": str(msg.id), "content": msg.content, "edited_at": msg.edited_at.isoformat()}
    conv_id = str(msg.conversation_id)
    uid = str(user.id)
    transaction.on_commit(lambda: _broadcast_event(conv_id, "message.edited", payload, uid))
    return msg


@transaction.atomic
def delete_message_for_me(user: User, message_id) -> bool:
    """Masque un message uniquement pour l'utilisateur courant ('Supprimer pour moi')."""
    msg = _get_accessible_message(message_id, user)
    MessageHiddenForUser.objects.get_or_create(message=msg, user=user)
    return True


@transaction.atomic
def delete_message_for_everyone(user: User, message_id) -> Message:
    """Supprime le contenu d'un message pour tous les participants (auteur ou modérateur)."""
    msg = _get_accessible_message(message_id, user)
    part = _assert_participant(msg.conversation_id, user)
    is_mod = part.role in (ParticipantRole.ADMIN, ParticipantRole.OWNER, ParticipantRole.MODERATOR)
    if msg.sender_id != user.pk and not is_mod:
        raise PermissionDeniedError("Seul l'auteur ou un modérateur peut supprimer ce message pour tout le monde.")

    msg.content = None
    msg.attachment_url = None
    msg.attachment_name = None
    msg.attachment_mime = None
    msg.deleted_for_everyone_at = timezone.now()
    msg.save(
        update_fields=[
            "content",
            "attachment_url",
            "attachment_name",
            "attachment_mime",
            "deleted_for_everyone_at",
            "updated_at",
        ]
    )
    payload = {"message_id": str(msg.id), "deleted_for_everyone_at": msg.deleted_for_everyone_at.isoformat()}
    conv_id = str(msg.conversation_id)
    uid = str(user.id)
    transaction.on_commit(lambda: _broadcast_event(conv_id, "message.deleted", payload, uid))
    return msg


# ── Transfert ────────────────────────────────────────────────────────────────

@transaction.atomic
def forward_message(user: User, message_id, target_conversation_id) -> Message:
    """Transfère un message existant vers une autre conversation dont `user` est membre."""
    source = _get_accessible_message(message_id, user)
    if source.deleted_for_everyone_at is not None:
        raise DomainError("Impossible de transférer un message supprimé.")
    if source.is_view_once:
        raise DomainError("Impossible de transférer un média en vue unique.")

    target_part = _assert_participant(target_conversation_id, user)
    target_conv = target_part.conversation

    content = source.content or (f"📎 {source.attachment_name}" if source.attachment_name else "Message transféré")
    forwarded = send_message(target_conv, user, content=content)
    forwarded.forwarded_from = source
    if source.attachment_url and not forwarded.attachment_url:
        forwarded.attachment_url = source.attachment_url
        forwarded.attachment_mime = source.attachment_mime
        forwarded.attachment_name = source.attachment_name
        forwarded.attachment_size_bytes = source.attachment_size_bytes
    forwarded.save(
        update_fields=[
            "forwarded_from",
            "attachment_url",
            "attachment_mime",
            "attachment_name",
            "attachment_size_bytes",
        ]
    )
    return forwarded


# ── Messages favoris / étoilés & Rappels ─────────────────────────────────────

@transaction.atomic
def toggle_star_message(user: User, message_id) -> bool:
    """Ajoute ou retire un message des favoris de l'utilisateur."""
    msg = _get_accessible_message(message_id, user)
    existing = StarredMessage.objects.filter(message=msg, user=user).first()
    if existing:
        existing.delete()
        return False
    StarredMessage.objects.create(message=msg, user=user)
    return True


def list_starred_messages(user: User):
    """Retourne tous les messages étoilés par l'utilisateur."""
    return (
        StarredMessage.objects.filter(user=user)
        .select_related("message", "message__sender", "message__conversation")
        .order_by("-created_at")
    )


@transaction.atomic
def create_message_reminder(user: User, message_id, remind_at: datetime, note: str = "") -> MessageReminder:
    """Planifie un rappel sur un message à une date future."""
    msg = _get_accessible_message(message_id, user)
    if remind_at <= timezone.now():
        raise DomainError("La date de rappel doit être dans le futur.")
    return MessageReminder.objects.create(
        message=msg,
        user=user,
        remind_at=remind_at,
        note=(note or "").strip()[:160],
    )


# ── Médias Vue Unique (View Once) & Messages éphémères ───────────────────────

@transaction.atomic
def open_view_once_media(user: User, message_id) -> dict[str, Any]:
    """Consulte un média 'Vue unique' une seule fois puis invalide son accès."""
    msg = _get_accessible_message(message_id, user)
    if not msg.is_view_once:
        raise DomainError("Ce message n'est pas un média vue unique.")
    if msg.view_once_opened_at is not None or not msg.attachment_url:
        raise DomainError("Ce média vue unique a déjà été consulté et détruit.", code="view_once_expired")

    url = msg.attachment_url
    mime = msg.attachment_mime
    msg.view_once_opened_at = timezone.now()
    msg.attachment_url = None
    msg.save(update_fields=["view_once_opened_at", "attachment_url", "updated_at"])
    return {"attachment_url": url, "attachment_mime": mime, "opened_at": msg.view_once_opened_at.isoformat()}


@transaction.atomic
def set_disappearing_timer(user: User, conversation_id, seconds: int) -> Conversation:
    """Configure la durée d'auto-suppression des messages d'une conversation (0, 24h, 7j, 90j)."""
    part = _assert_participant(conversation_id, user)
    if seconds not in ALLOWED_DISAPPEARING_SECONDS:
        raise DomainError("Durée éphémère invalide (0, 86400, 604800 ou 7776000 secondes).")
    conv = part.conversation
    conv.disappearing_seconds = seconds
    conv.save(update_fields=["disappearing_seconds", "updated_at"])
    return conv


@transaction.atomic
def set_conversation_wallpaper(user: User, conversation_id, wallpaper: str) -> Conversation:
    """Définit le fond d'écran personnalisé d'une conversation."""
    part = _assert_participant(conversation_id, user)
    conv = part.conversation
    conv.wallpaper = (wallpaper or "").strip()[:32]
    conv.save(update_fields=["wallpaper", "updated_at"])
    return conv


@transaction.atomic
def toggle_conversation_lock(user: User, conversation_id) -> bool:
    """Verrouille ou déverrouille une conversation par Chat Lock (nécessite un PIN configuré)."""
    from accounts.services.profile import get_user_settings

    settings_obj = get_user_settings(user)
    if not settings_obj.chat_lock_enabled or not settings_obj.chat_lock_pin_hash:
        raise DomainError("Configurez d'abord un code PIN dans Sécurité avant de verrouiller un chat.")
    part = _assert_participant(conversation_id, user)
    part.is_locked = not part.is_locked
    part.save(update_fields=["is_locked"])
    return part.is_locked


# ── Sondages interactifs ─────────────────────────────────────────────────────

@transaction.atomic
def create_poll(
    user: User,
    conversation_id,
    *,
    question: str,
    options: list[str],
    allows_multiple: bool = False,
    is_anonymous: bool = False,
) -> Poll:
    """Crée un sondage interactif (2 à 10 options) dans une conversation."""
    part = _assert_participant(conversation_id, user)
    cleaned_q = (question or "").strip()
    cleaned_opts = [o.strip()[:120] for o in options if o and o.strip()]
    if len(cleaned_q) < 3 or len(cleaned_q) > 255:
        raise DomainError("La question du sondage doit contenir entre 3 et 255 caractères.")
    if len(cleaned_opts) < 2 or len(cleaned_opts) > 10:
        raise DomainError("Un sondage doit comporter entre 2 et 10 options.")

    poll = Poll.objects.create(
        conversation=part.conversation,
        creator=user,
        question=cleaned_q,
        allows_multiple=bool(allows_multiple),
        is_anonymous=bool(is_anonymous),
    )
    PollOption.objects.bulk_create(
        [PollOption(poll=poll, text=opt, order=idx) for idx, opt in enumerate(cleaned_opts)]
    )
    return poll


@transaction.atomic
def vote_poll(user: User, poll_id, option_id) -> dict[str, Any]:
    """Enregistre ou retire le vote d'un participant sur une option de sondage."""
    poll = Poll.objects.select_related("conversation").filter(pk=poll_id).first()
    if poll is None:
        raise DomainError("Sondage introuvable.")
    if poll.closed_at is not None:
        raise DomainError("Ce sondage est clôturé.")
    _assert_participant(poll.conversation_id, user)

    option = PollOption.objects.filter(pk=option_id, poll=poll).first()
    if option is None:
        raise DomainError("Option de sondage invalide.")

    existing = PollVote.objects.filter(poll=poll, option=option, user=user).first()
    if existing:
        existing.delete()
    else:
        if not poll.allows_multiple:
            PollVote.objects.filter(poll=poll, user=user).delete()
        PollVote.objects.create(poll=poll, option=option, user=user)

    return serialize_poll(poll, user)


def serialize_poll(poll: Poll, viewer: User) -> dict[str, Any]:
    """Formate un sondage avec totaux par option et choix courants du viewer."""
    options = list(poll.options.all())
    votes = list(PollVote.objects.filter(poll=poll).select_related("user"))
    total_votes = len(votes)
    by_opt: dict[Any, list[PollVote]] = {}
    for v in votes:
        by_opt.setdefault(v.option_id, []).append(v)

    return {
        "id": str(poll.id),
        "conversation_id": str(poll.conversation_id),
        "question": poll.question,
        "allows_multiple": poll.allows_multiple,
        "is_anonymous": poll.is_anonymous,
        "total_votes": total_votes,
        "options": [
            {
                "id": str(opt.id),
                "text": opt.text,
                "votes": len(by_opt.get(opt.id, [])),
                "percent": round((len(by_opt.get(opt.id, [])) / total_votes) * 100) if total_votes else 0,
                "voted_by_me": any(v.user_id == viewer.pk for v in by_opt.get(opt.id, [])),
                "voters": [] if poll.is_anonymous else [v.user.display_name for v in by_opt.get(opt.id, [])],
            }
            for opt in options
        ],
    }


# ── Galerie médias / liens / documents & Recherche avancée ──────────────────

def get_conversation_media_gallery(user: User, conversation_id) -> dict[str, list[Message]]:
    """Retourne les photos/vidéos, documents, vocaux et liens partagés dans une conversation."""
    _assert_participant(conversation_id, user)
    base = (
        Message.objects.filter(
            conversation_id=conversation_id,
            deleted_for_everyone_at__isnull=True,
            is_dispatched=True,
        )
        .exclude(hidden_for__user=user)
        .select_related("sender")
        .order_by("-created_at")
    )
    media = list(
        base.filter(is_view_once=False, attachment_url__isnull=False).filter(
            Q(attachment_mime__startswith="image/") | Q(attachment_mime__startswith="video/")
        )[:100]
    )
    voice = list(base.filter(Q(is_voice=True) | Q(attachment_mime__startswith="audio/"))[:100])
    documents = list(
        base.filter(attachment_url__isnull=False)
        .exclude(attachment_mime__startswith="image/")
        .exclude(attachment_mime__startswith="video/")
        .exclude(attachment_mime__startswith="audio/")[:100]
    )
    links = list(base.filter(Q(content__icontains="http://") | Q(content__icontains="https://"))[:100])
    return {"media": media, "voice": voice, "documents": documents, "links": links}


def search_messages_advanced(
    user: User,
    *,
    query: str = "",
    conversation_id=None,
    sender_id=None,
    media_type: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
):
    """Recherche avancée filtrable par texte, expéditeur, plage de dates et type (images/documents/voice/links)."""
    conv_ids = Conversation.objects.for_user(user).values_list("id", flat=True)
    qs = (
        Message.objects.filter(
            conversation_id__in=conv_ids,
            deleted_for_everyone_at__isnull=True,
            is_dispatched=True,
        )
        .exclude(hidden_for__user=user)
        .select_related("sender", "conversation")
    )
    if conversation_id:
        qs = qs.filter(conversation_id=conversation_id)
    if sender_id:
        qs = qs.filter(sender_id=sender_id)
    if query and query.strip():
        qs = qs.filter(Q(content__icontains=query.strip()) | Q(attachment_name__icontains=query.strip()))
    if media_type == "images":
        qs = qs.filter(attachment_mime__startswith="image/")
    elif media_type == "documents":
        qs = qs.filter(attachment_url__isnull=False).exclude(attachment_mime__startswith="image/").exclude(attachment_mime__startswith="audio/")
    elif media_type == "voice":
        qs = qs.filter(Q(is_voice=True) | Q(attachment_mime__startswith="audio/"))
    elif media_type == "links":
        qs = qs.filter(Q(content__icontains="http://") | Q(content__icontains="https://"))
    if date_from:
        qs = qs.filter(created_at__gte=date_from)
    if date_to:
        qs = qs.filter(created_at__lte=date_to)
    return qs.order_by("-created_at")[:100]
