"""Services métier des communautés (création, découverte, adhésion, modération)."""

import logging

from django.db import transaction
from django.db.models import Count, Q, QuerySet
from django.utils import timezone

from accounts.models import User
from chat.models import Conversation, ConversationParticipant
from communities.models import Community, CommunityMember
from communities.services.participant_sync import sync_community_participant
from core.enums import (
    CommunityCategory,
    CommunityRole,
    CommunityVisibility,
    ConversationType,
    MembershipStatus,
)
from core.exceptions import ConflictError, DomainError, NotFoundError, PermissionDeniedError

logger = logging.getLogger(__name__)
MAX_COMMUNITY_MEMBERS_LIMIT = 5000


def _assert_moderator_or_owner(community: Community, actor: User) -> CommunityMember:
    member = CommunityMember.objects.filter(
        community=community,
        user=actor,
        membership_status=MembershipStatus.ACTIVE,
    ).first()
    if member is None or member.role not in {CommunityRole.OWNER, CommunityRole.MODERATOR}:
        raise PermissionDeniedError("Action réservée au propriétaire ou aux modérateurs.")
    return member


@transaction.atomic
def create_community(
    owner: User,
    *,
    name: str,
    description: str,
    category: str = CommunityCategory.OTHER,
    visibility: str = CommunityVisibility.PUBLIC,
    max_members: int = MAX_COMMUNITY_MEMBERS_LIMIT,
) -> Community:
    """Crée une communauté, son canal général Conversation(type=community) et le membre owner."""
    cleaned_name = (name or "").strip()
    cleaned_desc = (description or "").strip()
    if not cleaned_name or len(cleaned_name) > 100:
        raise DomainError("Le nom de la communauté est obligatoire (100 caractères max).")
    if not cleaned_desc or len(cleaned_desc) > 500:
        raise DomainError("La description est obligatoire (500 caractères max).")
    if Community.objects.filter(name__iexact=cleaned_name).exists():
        raise ConflictError("Une communauté portant ce nom existe déjà.")
    if category not in CommunityCategory.values:
        raise DomainError("Catégorie de communauté invalide.")
    if visibility not in CommunityVisibility.values:
        raise DomainError("Visibilité de communauté invalide.")
    if max_members < 2 or max_members > MAX_COMMUNITY_MEMBERS_LIMIT:
        raise DomainError(f"max_members doit être compris entre 2 et {MAX_COMMUNITY_MEMBERS_LIMIT}.")

    conversation = Conversation.objects.create(
        type=ConversationType.COMMUNITY,
        name=cleaned_name,
        created_by=owner,
    )
    community = Community.objects.create(
        name=cleaned_name,
        description=cleaned_desc,
        category=category,
        visibility=visibility,
        owner=owner,
        conversation=conversation,
        max_members=max_members,
    )
    owner_member = CommunityMember.objects.create(
        community=community,
        user=owner,
        role=CommunityRole.OWNER,
        membership_status=MembershipStatus.ACTIVE,
    )
    sync_community_participant(owner_member)
    return community


def discover_communities(*, query: str = "", category: str = "") -> QuerySet[Community]:
    """Découverte des communautés filtrées par nom et/ou catégorie."""
    qs = Community.objects.select_related("owner", "conversation").annotate(
        active_members_count=Count(
            "members",
            filter=Q(members__membership_status=MembershipStatus.ACTIVE),
        )
    )
    if query and query.strip():
        qs = qs.filter(Q(name__icontains=query.strip()) | Q(description__icontains=query.strip()))
    if category and category in CommunityCategory.values:
        qs = qs.filter(category=category)
    return qs.order_by("-created_at")


@transaction.atomic
def join_community(community: Community, user: User) -> CommunityMember:
    """Adhésion publique instantanée ou demande en attente si la communauté est privée."""
    existing = CommunityMember.objects.filter(community=community, user=user).first()
    if existing:
        if existing.membership_status == MembershipStatus.BANNED:
            raise PermissionDeniedError("Vous êtes banni de cette communauté.")
        if existing.membership_status == MembershipStatus.ACTIVE:
            sync_community_participant(existing)
            return existing
        if existing.membership_status == MembershipStatus.PENDING:
            return existing

    active_count = CommunityMember.objects.filter(
        community=community,
        membership_status=MembershipStatus.ACTIVE,
    ).count()
    if active_count >= community.max_members:
        raise DomainError("Cette communauté a atteint sa capacité maximale.")

    target_status = (
        MembershipStatus.ACTIVE
        if community.visibility == CommunityVisibility.PUBLIC
        else MembershipStatus.PENDING
    )
    member = CommunityMember.objects.create(
        community=community,
        user=user,
        role=CommunityRole.MEMBER,
        membership_status=target_status,
    )
    sync_community_participant(member)
    return member


@transaction.atomic
def approve_member(community: Community, actor: User, target: User) -> CommunityMember:
    """Valide une demande d'adhésion en attente (communauté privée)."""
    _assert_moderator_or_owner(community, actor)
    member = CommunityMember.objects.filter(
        community=community,
        user=target,
        membership_status=MembershipStatus.PENDING,
    ).first()
    if member is None:
        raise NotFoundError("Aucune demande d'adhésion en attente pour cet utilisateur.")

    active_count = CommunityMember.objects.filter(
        community=community,
        membership_status=MembershipStatus.ACTIVE,
    ).count()
    if active_count >= community.max_members:
        raise DomainError("Cette communauté a atteint sa capacité maximale.")

    member.membership_status = MembershipStatus.ACTIVE
    member.save(update_fields=["membership_status"])
    sync_community_participant(member)
    return member


@transaction.atomic
def update_community_member_role(
    community: Community, actor: User, target: User, role: str
) -> CommunityMember:
    """Promeut ou rétrograde un membre actif (seul le propriétaire peut nommer un modérateur)."""
    actor_member = CommunityMember.objects.filter(
        community=community,
        user=actor,
        membership_status=MembershipStatus.ACTIVE,
    ).first()
    if actor_member is None or actor_member.role != CommunityRole.OWNER:
        raise PermissionDeniedError("Seul le propriétaire peut modifier les rôles.")
    if role not in {CommunityRole.MODERATOR, CommunityRole.MEMBER}:
        raise DomainError("Rôle invalide (moderator ou member).")

    target_member = CommunityMember.objects.filter(
        community=community,
        user=target,
        membership_status=MembershipStatus.ACTIVE,
    ).first()
    if target_member is None:
        raise NotFoundError("Membre actif introuvable.")
    if target_member.role == CommunityRole.OWNER:
        raise DomainError("Impossible de modifier le rôle du propriétaire.")

    target_member.role = role
    target_member.save(update_fields=["role"])
    sync_community_participant(target_member)
    logger.info("Rôle communauté changé (community_id=%s, target_id=%s, role=%s)", community.pk, target.pk, role)
    return target_member


@transaction.atomic
def remove_or_ban_member(community: Community, actor: User, target: User, *, ban: bool = False) -> None:
    """Quitte la communauté (actor == target) ou exclut/bannit un membre (owner/moderator)."""
    member = CommunityMember.objects.filter(community=community, user=target).first()
    if member is None:
        raise NotFoundError("Membre introuvable dans cette communauté.")
    if member.role == CommunityRole.OWNER:
        raise DomainError("Le propriétaire ne peut pas être retiré ou banni.")

    if actor.pk != target.pk:
        _assert_moderator_or_owner(community, actor)

    if ban:
        member.membership_status = MembershipStatus.BANNED
        member.save(update_fields=["membership_status"])
        sync_community_participant(member)
    else:
        ConversationParticipant.objects.filter(
            conversation=community.conversation,
            user=target,
            left_at__isnull=True,
        ).update(left_at=timezone.now())
        member.delete()
