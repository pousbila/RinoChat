"""Services métier d'envoi, accusés de réception et diffusion WebSocket des messages."""

import logging
from datetime import datetime, timedelta
from typing import Any

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.core.exceptions import ValidationError
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from accounts.models import User
from chat.models import Conversation, ConversationParticipant, Message
from core.enums import ConversationType, MessageStatus, ParticipantRole
from core.exceptions import BlockedUserError, DomainError, PermissionDeniedError
from core.validators import (
    ATTACHMENT_MIMES,
    MAX_ATTACHMENT_BYTES,
    build_uuid_storage_path,
    validate_uploaded_file,
)
from moderation.services.blocking import is_blocked_between

logger = logging.getLogger(__name__)
MAX_MESSAGE_LENGTH = 4096


def _broadcast_event(conversation_id: str, event_type: str, payload: dict[str, Any], sender_id: str) -> None:
    """Diffuse un événement JSON conforme à AGENT.md §6 sur le groupe Channels."""
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return
    try:
        async_to_sync(channel_layer.group_send)(
            f"chat_{conversation_id}",
            {
                "type": "chat.event",
                "event": {
                    "type": event_type,
                    "payload": payload,
                    "timestamp": timezone.now().isoformat(),
                    "sender_id": sender_id,
                },
            },
        )
    except Exception:
        logger.debug("Diffusion WebSocket ignorée (channel layer indisponible, conv=%s)", conversation_id)


def serialize_message_payload(message: Message) -> dict[str, Any]:
    """Formate un message pour le payload WebSocket / JSON (V1 + V2)."""
    reply_payload = None
    if message.reply_to_id:
        ref = message.reply_to
        reply_payload = {
            "id": str(ref.id),
            "sender_name": ref.sender.display_name if ref.sender_id else "",
            "content": (ref.content or (f"📎 {ref.attachment_name}" if ref.attachment_name else ""))[:120],
        }
    return {
        "id": str(message.id),
        "conversation_id": str(message.conversation_id),
        "sender_id": str(message.sender_id),
        "sender_name": message.sender.display_name,
        "sender_initials": message.sender.initials,
        "content": "" if message.deleted_for_everyone_at else (message.content or ""),
        "attachment_url": None if (message.is_view_once or message.deleted_for_everyone_at) else message.attachment_url,
        "attachment_mime": message.attachment_mime,
        "attachment_name": message.attachment_name,
        "attachment_size_bytes": message.attachment_size_bytes,
        "reply_to": reply_payload,
        "forwarded_from_id": str(message.forwarded_from_id) if message.forwarded_from_id else None,
        "edited_at": message.edited_at.isoformat() if message.edited_at else None,
        "deleted_for_everyone_at": message.deleted_for_everyone_at.isoformat() if message.deleted_for_everyone_at else None,
        "is_voice": message.is_voice,
        "voice_duration_seconds": message.voice_duration_seconds,
        "is_view_once": message.is_view_once,
        "view_once_opened": message.view_once_opened_at is not None,
        "is_silent": message.is_silent,
        "is_encrypted": message.is_encrypted,
        "location": (
            {"lat": message.location_lat, "lng": message.location_lng, "label": message.location_label}
            if message.location_lat is not None and message.location_lng is not None
            else None
        ),
        "link_preview": message.link_preview_json,
        "status": message.status,
        "created_at": message.created_at.isoformat(),
    }


def _assert_can_post(conversation: Conversation, sender: User) -> ConversationParticipant:
    """Vérifie appartenance active, blocage, canal lecture seule et mode lent."""
    part = ConversationParticipant.objects.filter(
        conversation=conversation,
        user=sender,
        left_at__isnull=True,
    ).first()
    if part is None:
        raise PermissionDeniedError("Vous n'êtes pas membre de cette conversation.")

    if conversation.type == ConversationType.DIRECT:
        other = (
            conversation.direct_user_high
            if conversation.direct_user_low_id == sender.pk
            else conversation.direct_user_low
        )
        if other and is_blocked_between(sender, other):
            raise BlockedUserError("Vous ne pouvez plus envoyer de messages à cet utilisateur.")

    is_mod = part.role in (ParticipantRole.ADMIN, ParticipantRole.OWNER, ParticipantRole.MODERATOR)
    if conversation.is_readonly_channel and not is_mod:
        raise PermissionDeniedError("Ce canal est en lecture seule (réservé aux modérateurs).")

    if conversation.slow_mode_seconds and not is_mod:
        last_sent = (
            Message.objects.filter(conversation=conversation, sender=sender)
            .order_by("-created_at")
            .values_list("created_at", flat=True)
            .first()
        )
        if last_sent and (timezone.now() - last_sent).total_seconds() < conversation.slow_mode_seconds:
            raise DomainError(
                f"Mode lent actif : attendez {conversation.slow_mode_seconds}s entre deux messages.",
                code="slow_mode_active",
            )
    return part


@transaction.atomic
def send_message(
    conversation: Conversation,
    sender: User,
    *,
    content: str | None = None,
    attachment: Any = None,
    reply_to_id: Any = None,
    is_voice: bool = False,
    voice_duration_seconds: int | None = None,
    is_view_once: bool = False,
    is_silent: bool = False,
    scheduled_for: datetime | None = None,
    location_lat: float | None = None,
    location_lng: float | None = None,
    location_label: str = "",
    is_encrypted: bool = False,
    broadcast: bool = True,
) -> Message:
    """Valide, persiste un message V1/V2 (texte, fichier, vocal, localisation, programmé, éphémère) et le diffuse."""
    _assert_can_post(conversation, sender)

    cleaned_content = (content or "").strip()
    has_location = location_lat is not None and location_lng is not None
    if not cleaned_content and attachment is None and not has_location:
        raise DomainError("Un message doit contenir du texte, un média ou une localisation.", code="empty_message")
    if len(cleaned_content) > MAX_MESSAGE_LENGTH:
        raise DomainError(
            f"Le message dépasse la limite de {MAX_MESSAGE_LENGTH} caractères.",
            code="message_too_long",
        )

    reply_to = None
    if reply_to_id:
        reply_to = Message.objects.filter(pk=reply_to_id, conversation=conversation).first()
        if reply_to is None:
            raise DomainError("Message cité introuvable dans cette conversation.")

    is_dispatched = True
    if scheduled_for is not None:
        if scheduled_for <= timezone.now():
            raise DomainError("La date d'envoi programmé doit être dans le futur.")
        is_dispatched = False

    attachment_url = None
    attachment_mime = None
    attachment_name = None
    attachment_size = None

    if attachment is not None:
        try:
            mime, safe_ext = validate_uploaded_file(
                attachment,
                allowed_mimes=ATTACHMENT_MIMES,
                max_bytes=MAX_ATTACHMENT_BYTES,
            )
        except ValidationError as exc:
            msg = exc.messages[0] if exc.messages else "Fichier invalide."
            raise DomainError(msg, code="invalid_attachment") from exc
        storage_path = build_uuid_storage_path("attachments", safe_ext)
        saved_path = default_storage.save(storage_path, attachment)
        attachment_url = default_storage.url(saved_path)
        attachment_mime = mime
        attachment_name = getattr(attachment, "name", "")[:255]
        attachment_size = getattr(attachment, "size", None)

    expires_at = None
    if conversation.disappearing_seconds:
        expires_at = timezone.now() + timedelta(seconds=conversation.disappearing_seconds)

    message = Message.objects.create(
        conversation=conversation,
        sender=sender,
        content=cleaned_content or None,
        attachment_url=attachment_url,
        attachment_mime=attachment_mime,
        attachment_name=attachment_name,
        attachment_size_bytes=attachment_size,
        reply_to=reply_to,
        is_voice=bool(is_voice),
        voice_duration_seconds=voice_duration_seconds,
        is_view_once=bool(is_view_once and attachment_url),
        is_silent=bool(is_silent),
        scheduled_for=scheduled_for,
        is_dispatched=is_dispatched,
        expires_at=expires_at,
        location_lat=location_lat if has_location else None,
        location_lng=location_lng if has_location else None,
        location_label=(location_label or "").strip()[:160] if has_location else "",
        is_encrypted=bool(is_encrypted or conversation.e2e_enabled),
        status=MessageStatus.SENT,
    )
    if is_dispatched:
        Conversation.objects.filter(pk=conversation.pk).update(updated_at=timezone.now())
    ConversationParticipant.objects.filter(conversation=conversation, user=sender).update(draft_text="")

    if broadcast and is_dispatched:
        payload = serialize_message_payload(message)
        conv_id = str(conversation.id)
        sender_id = str(sender.id)
        transaction.on_commit(lambda: _broadcast_event(conv_id, "message.new", payload, sender_id))
    return message


def list_messages(conversation: Conversation, user: User, *, after_id: str | None = None) -> QuerySet[Message]:
    """Liste les messages visibles d'une conversation autorisée (exclut masqués, non-expédiés et expirés)."""
    is_member = ConversationParticipant.objects.filter(
        conversation=conversation,
        user=user,
        left_at__isnull=True,
    ).exists()
    if not is_member:
        raise PermissionDeniedError("Accès refusé à cette conversation.")

    now = timezone.now()
    qs = (
        Message.objects.filter(conversation=conversation, is_dispatched=True)
        .exclude(hidden_for__user=user)
        .exclude(expires_at__isnull=False, expires_at__lte=now)
        .select_related("sender", "reply_to", "reply_to__sender", "forwarded_from")
        .prefetch_related("reactions")
    )
    if after_id:
        pivot = Message.objects.filter(conversation=conversation, pk=after_id).values_list("created_at", flat=True).first()
        if pivot is not None:
            qs = qs.filter(created_at__gt=pivot)
    return qs.order_by("-created_at")


@transaction.atomic
def mark_messages_delivered(conversation: Conversation, user: User, *, broadcast: bool = True) -> list[str]:
    """Passe en `delivered` les messages envoyés par d'autres participants."""
    qs = Message.objects.filter(
        conversation=conversation,
        status=MessageStatus.SENT,
    ).exclude(sender=user)
    ids = [str(mid) for mid in qs.values_list("id", flat=True)]
    if ids:
        qs.update(status=MessageStatus.DELIVERED, updated_at=timezone.now())
        if broadcast:
            conv_id = str(conversation.id)
            uid = str(user.id)
            transaction.on_commit(
                lambda: _broadcast_event(conv_id, "message.delivered", {"message_ids": ids}, uid)
            )
    return ids


@transaction.atomic
def mark_messages_read(conversation: Conversation, user: User, *, broadcast: bool = True) -> list[str]:
    """Passe en `read` les messages non lus (respecte la réciprocité read_receipts_enabled)."""
    from accounts.services.privacy import can_exchange_read_receipts

    ConversationParticipant.objects.filter(conversation=conversation, user=user).update(marked_unread=False)

    if conversation.type == ConversationType.DIRECT:
        other = (
            conversation.direct_user_high
            if conversation.direct_user_low_id == user.pk
            else conversation.direct_user_low
        )
        if other and not can_exchange_read_receipts(user, other):
            return []

    qs = Message.objects.filter(
        conversation=conversation,
        status__in=[MessageStatus.SENT, MessageStatus.DELIVERED],
    ).exclude(sender=user)
    ids = [str(mid) for mid in qs.values_list("id", flat=True)]
    if ids:
        qs.update(status=MessageStatus.READ, updated_at=timezone.now())
        if broadcast:
            conv_id = str(conversation.id)
            uid = str(user.id)
            transaction.on_commit(
                lambda: _broadcast_event(conv_id, "message.read", {"message_ids": ids}, uid)
            )
    return ids
