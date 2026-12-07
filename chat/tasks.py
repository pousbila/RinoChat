"""Tâches Celery V2 : envoi de messages programmés, purge éphémère et rappels."""

from celery import shared_task
from django.utils import timezone

from chat.models import Conversation, Message, MessageReminder
from chat.services.message import _broadcast_event, serialize_message_payload


@shared_task(name="chat.dispatch_scheduled_messages")
def dispatch_scheduled_messages_task() -> int:
    """Publie les messages programmés arrivés à échéance et les diffuse en WebSocket."""
    now = timezone.now()
    due = list(
        Message.objects.filter(is_dispatched=False, scheduled_for__lte=now)
        .select_related("sender", "conversation")
    )
    for msg in due:
        msg.is_dispatched = True
        msg.save(update_fields=["is_dispatched", "updated_at"])
        Conversation.objects.filter(pk=msg.conversation_id).update(updated_at=now)
        _broadcast_event(str(msg.conversation_id), "message.new", serialize_message_payload(msg), str(msg.sender_id))
    return len(due)


@shared_task(name="chat.purge_expired_messages")
def purge_expired_messages_task() -> int:
    """Supprime définitivement les messages éphémères arrivés à expiration."""
    deleted, _ = Message.objects.filter(expires_at__isnull=False, expires_at__lte=timezone.now()).delete()
    return deleted


@shared_task(name="chat.process_due_reminders")
def process_due_reminders_task() -> int:
    """Marque et notifie les rappels arrivés à échéance."""
    now = timezone.now()
    due = list(MessageReminder.objects.filter(sent_at__isnull=True, remind_at__lte=now).select_related("message"))
    for rem in due:
        rem.sent_at = now
        rem.save(update_fields=["sent_at"])
        _broadcast_event(
            str(rem.message.conversation_id),
            "message.reminder",
            {"reminder_id": str(rem.id), "message_id": str(rem.message_id), "note": rem.note},
            str(rem.user_id),
        )
    return len(due)
