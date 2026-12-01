"""Modèle Message — texte, pièce jointe et statut de livraison/lecture."""

import uuid

from django.conf import settings
from django.db import models

from core.enums import MessageStatus


class Message(models.Model):
    """Message échangé dans une conversation (1-to-1, groupe ou communauté)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.ForeignKey(
        "chat.Conversation",
        on_delete=models.CASCADE,
        related_name="messages",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_messages",
    )
    content = models.TextField(null=True, blank=True)
    attachment_url = models.CharField(max_length=500, null=True, blank=True)
    attachment_mime = models.CharField(max_length=120, null=True, blank=True)
    attachment_name = models.CharField(max_length=255, null=True, blank=True)
    attachment_size_bytes = models.PositiveIntegerField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=MessageStatus.choices, default=MessageStatus.SENT)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "chat_message"
        verbose_name = "message"
        verbose_name_plural = "messages"
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["conversation", "-created_at"], name="idx_message_conv_created"),
        ]

    def __str__(self):
        return f"Message({self.id})"
