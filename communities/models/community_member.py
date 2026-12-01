"""Modèle CommunityMember — source de vérité des rôles et statuts d'adhésion."""

import uuid

from django.conf import settings
from django.db import models

from core.enums import CommunityRole, MembershipStatus


class CommunityMember(models.Model):
    """Adhésion d'un utilisateur à une communauté (SCHEMA.md)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    community = models.ForeignKey(
        "communities.Community",
        on_delete=models.CASCADE,
        related_name="members",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="community_memberships",
    )
    role = models.CharField(
        max_length=16,
        choices=CommunityRole.choices,
        default=CommunityRole.MEMBER,
    )
    membership_status = models.CharField(
        max_length=16,
        choices=MembershipStatus.choices,
        default=MembershipStatus.ACTIVE,
    )
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "communities_member"
        verbose_name = "membre de communauté"
        verbose_name_plural = "membres de communauté"
        constraints = [
            models.UniqueConstraint(fields=["community", "user"], name="unique_community_member"),
        ]
        indexes = [
            models.Index(fields=["community", "membership_status"], name="idx_comm_member_status"),
        ]

    def __str__(self):
        return f"{self.user_id} ({self.role}/{self.membership_status}) in {self.community_id}"
