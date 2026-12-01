"""Modèle Community — espace thématique relié à son canal général Conversation."""

import uuid

from django.conf import settings
from django.db import models

from core.enums import CommunityCategory, CommunityVisibility


class Community(models.Model):
    """Communauté thématique (≤ 5 000 membres) avec canal général dédié (SCHEMA.md)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(max_length=500)
    category = models.CharField(
        max_length=20,
        choices=CommunityCategory.choices,
        default=CommunityCategory.OTHER,
    )
    visibility = models.CharField(
        max_length=16,
        choices=CommunityVisibility.choices,
        default=CommunityVisibility.PUBLIC,
    )
    avatar_url = models.URLField(null=True, blank=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="owned_communities",
    )
    conversation = models.OneToOneField(
        "chat.Conversation",
        on_delete=models.CASCADE,
        related_name="community",
    )
    max_members = models.PositiveIntegerField(default=5000)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "communities_community"
        verbose_name = "communauté"
        verbose_name_plural = "communautés"
        indexes = [
            models.Index(fields=["category", "visibility"], name="idx_community_cat_vis"),
        ]

    def __str__(self):
        return self.name
