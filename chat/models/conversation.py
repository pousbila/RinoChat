"""Modèle Conversation (direct, group, community) avec QuerySet anti-IDOR."""

import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

from core.enums import ConversationType


class ConversationQuerySet(models.QuerySet):
    """QuerySet métier assurant le filtrage anti-IDOR par utilisateur."""

    def for_user(self, user):
        """Retourne uniquement les conversations dont `user` est participant actif."""
        return self.filter(participants__user=user, participants__left_at__isnull=True).distinct()


class Conversation(models.Model):
    """Espace d'échange : 1-to-1 (direct), groupe (≤ 256) ou canal communauté (≤ 5 000)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    type = models.CharField(max_length=16, choices=ConversationType.choices, default=ConversationType.DIRECT)
    name = models.CharField(max_length=100, null=True, blank=True)
    avatar_url = models.URLField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_conversations",
    )
    direct_user_low = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="direct_conversations_low",
    )
    direct_user_high = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="direct_conversations_high",
    )
    pinned_message = models.ForeignKey(
        "chat.Message",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    invite_token = models.CharField(max_length=64, null=True, blank=True, unique=True)
    invite_expires_at = models.DateTimeField(null=True, blank=True)
    disappearing_seconds = models.PositiveIntegerField(default=0)
    slow_mode_seconds = models.PositiveIntegerField(default=0)
    require_join_approval = models.BooleanField(default=False)
    wallpaper = models.CharField(max_length=32, blank=True, default="")
    e2e_enabled = models.BooleanField(default=False)
    parent_community = models.ForeignKey(
        "communities.Community",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="channels",
    )
    is_readonly_channel = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ConversationQuerySet.as_manager()

    class Meta:
        db_table = "chat_conversation"
        verbose_name = "conversation"
        verbose_name_plural = "conversations"
        constraints = [
            models.UniqueConstraint(
                fields=["direct_user_low", "direct_user_high"],
                condition=Q(type=ConversationType.DIRECT),
                name="unique_direct_conversation_pair",
            ),
        ]
        indexes = [
            models.Index(fields=["type", "-updated_at"], name="idx_conv_type_updated"),
        ]

    def __str__(self):
        return self.name or f"{self.type}:{self.id}"
