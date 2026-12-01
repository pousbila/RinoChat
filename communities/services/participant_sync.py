"""Synchronisation CommunityMember <-> ConversationParticipant du canal général."""

from django.utils import timezone

from chat.models import ConversationParticipant
from communities.models import CommunityMember
from core.enums import MembershipStatus


def sync_community_participant(member: CommunityMember) -> ConversationParticipant | None:
    """Aligne le rôle et l'accès au canal général sur CommunityMember (SCHEMA.md)."""
    conversation = member.community.conversation
    if member.membership_status == MembershipStatus.ACTIVE:
        participant, created = ConversationParticipant.objects.get_or_create(
            conversation=conversation,
            user=member.user,
            defaults={"role": member.role, "left_at": None},
        )
        if not created and (participant.role != member.role or participant.left_at is not None):
            participant.role = member.role
            participant.left_at = None
            participant.save(update_fields=["role", "left_at"])
        return participant

    ConversationParticipant.objects.filter(
        conversation=conversation,
        user=member.user,
        left_at__isnull=True,
    ).update(left_at=timezone.now(), role=member.role)
    return None
