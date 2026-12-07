"""Services métier d'envoi, accusés de réception et diffusion WebSocket des messages."""

import logging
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
from core.enums import ConversationType, MessageStatus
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
    """Formate un message pour le payload WebSocket / JSON."""
    return {
        "id": str(message.id),
        "conversation_id": str(message.conversation_id),
        "sender_id": str(message.sender_id),
        "sender_name": message.sender.display_name,
        "sender_initials": message.sender.initials,
        "content": message.content or "",
        "attachment_url": message.attachment_url,
        "attachment_mime": message.attachment_mime,
        "attachment_name": message.attachment_name,
        "attachment_size_bytes": message.attachment_size_bytes,
        "status": message.status,
        "created_at": message.created_at.isoformat(),
    }


def _assert_can_post(conversation: Conversation, sender: User) -> None:
    """Vérifie appartenance active et absence de blocage en conversation directe."""
    is_member = ConversationParticipant.objects.filter(
        conversation=conversation,
        user=sender,
        left_at__isnull=True,
    ).exists()
    if not is_member:
        raise PermissionDeniedError("Vous n'êtes pas membre de cette conversation.")

    if conversation.type == ConversationType.DIRECT:
        other = (
            conversation.direct_user_high
            if conversation.direct_user_low_id == sender.pk
            else conversation.direct_user_low
        )
        if other and is_blocked_between(sender, other):
            raise BlockedUserError("Vous ne pouvez plus envoyer de messages à cet utilisateur.")


@transaction.atomic
def send_message(
    conversation: Conversation,
    sender: User,
    *,
    content: str | None = None,
    attachment: Any = None,
    broadcast: bool = True,
) -> Message:
    """Valide, persiste un message (texte et/ou fichier ≤ 25 Mo) et le diffuse après commit."""
    _assert_can_post(conversation, sender)

    cleaned_content = (content or "").strip()
    if not cleaned_content and attachment is None:
        raise DomainError("Un message doit contenir du texte ou une pièce jointe.", code="empty_message")
    if len(cleaned_content) > MAX_MESSAGE_LENGTH:
        raise DomainError(
            f"Le message dépasse la limite de {MAX_MESSAGE_LENGTH} caractères.",
            code="message_too_long",
        )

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

    message = Message.objects.create(
        conversation=conversation,
        sender=sender,
        content=cleaned_content or None,
        attachment_url=attachment_url,
        attachment_mime=attachment_mime,
        attachment_name=attachment_name,
        attachment_size_bytes=attachment_size,
        status=MessageStatus.SENT,
    )
    Conversation.objects.filter(pk=conversation.pk).update(updated_at=timezone.now())
    ConversationParticipant.objects.filter(conversation=conversation, user=sender).update(draft_text="")

    if broadcast:
        payload = serialize_message_payload(message)
        conv_id = str(conversation.id)
        sender_id = str(sender.id)
        transaction.on_commit(lambda: _broadcast_event(conv_id, "message.new", payload, sender_id))
    return message


def list_messages(conversation: Conversation, user: User, *, after_id: str | None = None) -> QuerySet[Message]:
    """Liste les messages d'une conversation autorisée (avec support resync `after_id`)."""
    is_member = ConversationParticipant.objects.filter(
        conversation=conversation,
        user=user,
        left_at__isnull=True,
    ).exists()
    if not is_member:
        raise PermissionDeniedError("Accès refusé à cette conversation.")

    qs = Message.objects.filter(conversation=conversation).select_related("sender")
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
