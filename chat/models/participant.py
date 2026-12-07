"""Modèle ConversationParticipant — appartenance, rôle et sourdine."""

import uuid

from django.conf import settings
from django.db import models

from core.enums import ParticipantRole


class ConversationParticipant(models.Model):
    """Lien entre un utilisateur et une conversation (SCHEMA.md)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.ForeignKey(
        "chat.Conversation",
        on_delete=models.CASCADE,
        related_name="participants",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="conversation_participations",
    )
    role = models.CharField(max_length=16, choices=ParticipantRole.choices, null=True, blank=True)
    muted_until = models.DateTimeField(null=True, blank=True)
    is_pinned = models.BooleanField(default=False)
    is_archived = models.BooleanField(default=False)
    marked_unread = models.BooleanField(default=False)
    draft_text = models.TextField(blank=True, default="")
    folder = models.CharField(max_length=32, blank=True, default="")
    is_locked = models.BooleanField(default=False)
    joined_at = models.DateTimeField(auto_now_add=True)
    left_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "chat_conversation_participant"
        verbose_name = "participant"
        verbose_name_plural = "participants"
        constraints = [
            models.UniqueConstraint(fields=["conversation", "user"], name="unique_conversation_participant"),
        ]
        indexes = [
            models.Index(fields=["user", "left_at"], name="idx_participant_user_active"),
            models.Index(fields=["user", "is_archived", "is_pinned"], name="idx_participant_org"),
        ]

    def __str__(self):
        return f"{self.user_id} in {self.conversation_id}"
