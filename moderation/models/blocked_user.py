"""Modèle BlockedUser — blocage cross-domaines entre utilisateurs (SCHEMA.md)."""

import uuid

from django.conf import settings
from django.db import models
from django.db.models import F, Q


class BlockedUser(models.Model):
    """Relation de blocage dirigée d'un utilisateur vers un autre."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    blocker = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="blocked_users",
    )
    blocked = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="blocked_by",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "moderation_blocked_user"
        verbose_name = "utilisateur bloqué"
        verbose_name_plural = "utilisateurs bloqués"
        constraints = [
            models.UniqueConstraint(fields=["blocker", "blocked"], name="unique_blocked_user_pair"),
            models.CheckConstraint(condition=~Q(blocker=F("blocked")), name="prevent_self_block"),
        ]
        indexes = [
            models.Index(fields=["blocker", "blocked"], name="idx_blocked_pair"),
            models.Index(fields=["blocked", "blocker"], name="idx_blocked_reverse_pair"),
        ]

    def __str__(self):
        return f"{self.blocker_id} -> {self.blocked_id}"
