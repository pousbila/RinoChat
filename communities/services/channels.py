"""Services V2.2 pour les sous-canaux thématiques et le mode lent des communautés."""

from django.db import transaction

from accounts.models import User
from chat.models import Conversation, ConversationParticipant
from communities.models import Community, CommunityMember
from core.enums import CommunityRole, ConversationType, MembershipStatus, ParticipantRole
from core.exceptions import DomainError, PermissionDeniedError
from moderation.services.reports import log_moderation_action


def _assert_community_moderator(community: Community, actor: User) -> CommunityMember:
    member = CommunityMember.objects.filter(
        community=community,
        user=actor,
        membership_status=MembershipStatus.ACTIVE,
        role__in=[CommunityRole.OWNER, CommunityRole.MODERATOR],
    ).first()
    if member is None:
        raise PermissionDeniedError("Action réservée au propriétaire ou modérateur de la communauté.")
    return member


@transaction.atomic
def create_community_channel(
    community: Community,
    actor: User,
    *,
    name: str,
    is_readonly: bool = False,
    slow_mode_seconds: int = 0,
) -> Conversation:
    """Crée un sous-canal thématique (#annonces, #entraide…) et y synchronise les membres actifs."""
    _assert_community_moderator(community, actor)
    cleaned = (name or "").strip().lstrip("#")
    if len(cleaned) < 2 or len(cleaned) > 60:
        raise DomainError("Le nom du canal doit contenir entre 2 et 60 caractères.")
    if slow_mode_seconds < 0 or slow_mode_seconds > 3600:
        raise DomainError("Le mode lent doit être compris entre 0 et 3600 secondes.")

    channel_name = f"{community.name} · #{cleaned}"
    conv = Conversation.objects.create(
        type=ConversationType.COMMUNITY,
        name=channel_name[:100],
        created_by=actor,
        parent_community=community,
        is_readonly_channel=bool(is_readonly),
        slow_mode_seconds=slow_mode_seconds,
    )
    active_members = CommunityMember.objects.filter(
        community=community,
        membership_status=MembershipStatus.ACTIVE,
    ).select_related("user")
    role_map = {
        CommunityRole.OWNER: ParticipantRole.OWNER,
        CommunityRole.MODERATOR: ParticipantRole.MODERATOR,
        CommunityRole.MEMBER: ParticipantRole.MEMBER,
    }
    ConversationParticipant.objects.bulk_create(
        [
            ConversationParticipant(
                conversation=conv,
                user=m.user,
                role=role_map.get(m.role, ParticipantRole.MEMBER),
            )
            for m in active_members
        ],
        ignore_conflicts=True,
    )
    log_moderation_action(actor, "community.channel.create", "conversation", conv.id, details=channel_name)
    return conv


def list_community_channels(community: Community) -> list[Conversation]:
    """Retourne le canal principal suivi des sous-canaux thématiques de la communauté."""
    channels = [community.conversation]
    channels.extend(list(Conversation.objects.filter(parent_community=community).order_by("created_at")))
    return channels


@transaction.atomic
def set_channel_slow_mode(conversation: Conversation, actor: User, seconds: int) -> Conversation:
    """Configure le mode lent (anti-flood, en secondes) d'un groupe ou canal de communauté."""
    part = ConversationParticipant.objects.filter(
        conversation=conversation,
        user=actor,
        left_at__isnull=True,
        role__in=[ParticipantRole.ADMIN, ParticipantRole.OWNER, ParticipantRole.MODERATOR],
    ).first()
    if part is None:
        raise PermissionDeniedError("Seul un administrateur ou modérateur peut régler le mode lent.")
    if seconds < 0 or seconds > 3600:
        raise DomainError("Le délai du mode lent doit être entre 0 et 3600 secondes.")
    conversation.slow_mode_seconds = seconds
    conversation.save(update_fields=["slow_mode_seconds", "updated_at"])
    log_moderation_action(actor, "channel.slow_mode", "conversation", conversation.id, details=f"{seconds}s")
    return conversation
