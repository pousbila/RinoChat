"""Services métier pour les groupes privés (Conversation.type=group, ≤ 256 membres)."""

import logging
import secrets
from datetime import timedelta
from typing import Iterable

from django.db import transaction
from django.utils import timezone

from accounts.models import User
from chat.models import Conversation, ConversationParticipant, GroupJoinRequest, Message
from core.enums import ConversationType, GroupInvitePrivacy, JoinRequestStatus, ParticipantRole
from core.exceptions import BlockedUserError, DomainError, NotFoundError, PermissionDeniedError
from moderation.services.blocking import is_blocked_between

logger = logging.getLogger(__name__)
MAX_GROUP_MEMBERS = 256
GROUP_INVITE_EXPIRY_DAYS = 7
PIN_ALLOWED_ROLES = {ParticipantRole.ADMIN, ParticipantRole.OWNER, ParticipantRole.MODERATOR}


def _assert_group_admin(conversation: Conversation, actor: User) -> ConversationParticipant:
    if conversation.type != ConversationType.GROUP:
        raise DomainError("Cette action s'applique uniquement aux groupes.")
    participant = ConversationParticipant.objects.filter(
        conversation=conversation,
        user=actor,
        left_at__isnull=True,
    ).first()
    if participant is None or participant.role != ParticipantRole.ADMIN:
        raise PermissionDeniedError("Seul un administrateur du groupe peut effectuer cette action.")
    return participant


@transaction.atomic
def create_group(creator: User, name: str, member_ids: Iterable | None = None) -> Conversation:
    """Crée un groupe privé (≤ 256 membres) avec le créateur en tant qu'admin."""
    cleaned_name = (name or "").strip()
    if not cleaned_name or len(cleaned_name) > 100:
        raise DomainError("Le nom du groupe est obligatoire (100 caractères max).")

    conversation = Conversation.objects.create(
        type=ConversationType.GROUP,
        name=cleaned_name,
        created_by=creator,
    )
    ConversationParticipant.objects.create(
        conversation=conversation,
        user=creator,
        role=ParticipantRole.ADMIN,
    )

    if member_ids:
        unique_ids = [uid for uid in set(member_ids) if str(uid) != str(creator.pk)]
        if len(unique_ids) + 1 > MAX_GROUP_MEMBERS:
            raise DomainError(f"Un groupe ne peut pas dépasser {MAX_GROUP_MEMBERS} membres.")
        users = User.objects.filter(pk__in=unique_ids, is_active=True)
        for member in users:
            if is_blocked_between(creator, member):
                continue
            ConversationParticipant.objects.get_or_create(
                conversation=conversation,
                user=member,
                defaults={"role": ParticipantRole.MEMBER},
            )
    return conversation


@transaction.atomic
def add_group_member(conversation: Conversation, actor: User, target: User) -> ConversationParticipant:
    """Ajoute un membre à un groupe (admin requis, respecte blocage, confidentialité et limite 256)."""
    _assert_group_admin(conversation, actor)

    if is_blocked_between(actor, target):
        raise BlockedUserError("Impossible d'ajouter cet utilisateur en raison d'un blocage.")

    target_settings = getattr(target, "settings", None)
    if target_settings and target_settings.privacy_group_invite == GroupInvitePrivacy.CONTACTS:
        has_direct = Conversation.objects.filter(
            type=ConversationType.DIRECT,
            participants__user=actor,
            participants__left_at__isnull=True,
        ).filter(
            participants__user=target,
            participants__left_at__isnull=True,
        ).exists()
        if not has_direct:
            raise PermissionDeniedError("Cet utilisateur n'accepte les invitations que de ses contacts.")

    active_count = ConversationParticipant.objects.filter(
        conversation=conversation,
        left_at__isnull=True,
    ).count()
    existing = ConversationParticipant.objects.filter(conversation=conversation, user=target).first()
    if existing and existing.left_at is None:
        return existing
    if active_count >= MAX_GROUP_MEMBERS:
        raise DomainError(f"Le groupe a atteint la limite de {MAX_GROUP_MEMBERS} membres.")

    if existing:
        existing.left_at = None
        existing.role = ParticipantRole.MEMBER
        existing.save(update_fields=["left_at", "role"])
        return existing

    return ConversationParticipant.objects.create(
        conversation=conversation,
        user=target,
        role=ParticipantRole.MEMBER,
    )


@transaction.atomic
def remove_group_member(conversation: Conversation, actor: User, target: User) -> None:
    """Retire un membre du groupe (par un admin) ou permet à un membre de quitter."""
    if conversation.type != ConversationType.GROUP:
        raise DomainError("Cette action s'applique uniquement aux groupes.")

    if actor.pk != target.pk:
        _assert_group_admin(conversation, actor)

    participant = ConversationParticipant.objects.filter(
        conversation=conversation,
        user=target,
        left_at__isnull=True,
    ).first()
    if participant is None:
        raise NotFoundError("Membre introuvable dans ce groupe.")

    participant.left_at = timezone.now()
    participant.save(update_fields=["left_at"])


@transaction.atomic
def update_member_role(conversation: Conversation, actor: User, target: User, role: str) -> ConversationParticipant:
    """Promeut ou rétrograde un membre d'un groupe (admin | member)."""
    _assert_group_admin(conversation, actor)
    if role not in {ParticipantRole.ADMIN, ParticipantRole.MEMBER}:
        raise DomainError("Rôle de groupe invalide (admin ou member).")

    participant = ConversationParticipant.objects.filter(
        conversation=conversation,
        user=target,
        left_at__isnull=True,
    ).first()
    if participant is None:
        raise NotFoundError("Membre introuvable dans ce groupe.")

    participant.role = role
    participant.save(update_fields=["role"])
    logger.info("Rôle mis à jour (conv_id=%s, target_id=%s, role=%s)", conversation.pk, target.pk, role)
    return participant


@transaction.atomic
def pin_message(conversation: Conversation, actor: User, message: Message | None) -> Conversation:
    """Épingle (ou désépingle si None) un message dans un groupe ou une communauté."""
    participant = ConversationParticipant.objects.filter(
        conversation=conversation,
        user=actor,
        left_at__isnull=True,
    ).first()
    if participant is None or participant.role not in PIN_ALLOWED_ROLES:
        raise PermissionDeniedError("Seul un administrateur ou modérateur peut épingler un message.")

    if message is not None and message.conversation_id != conversation.pk:
        raise DomainError("Le message n'appartient pas à cette conversation.")

    conversation.pinned_message = message
    conversation.save(update_fields=["pinned_message", "updated_at"])
    return conversation


@transaction.atomic
def generate_group_invite_token(conversation: Conversation, actor: User) -> str:
    """Génère un token d'invitation unique valable 7 jours (secrets.token_urlsafe)."""
    _assert_group_admin(conversation, actor)
    token = secrets.token_urlsafe(24)
    conversation.invite_token = token
    conversation.invite_expires_at = timezone.now() + timedelta(days=GROUP_INVITE_EXPIRY_DAYS)
    conversation.save(update_fields=["invite_token", "invite_expires_at"])
    return token


@transaction.atomic
def join_group_by_token(user: User, token: str) -> Conversation:
    """Permet de rejoindre un groupe via un lien d'invitation valide (< 7 jours)."""
    conversation = Conversation.objects.filter(
        type=ConversationType.GROUP,
        invite_token=token,
    ).first()
    if conversation is None or not conversation.invite_expires_at or conversation.invite_expires_at < timezone.now():
        raise DomainError("Lien d'invitation invalide ou expiré.", code="invalid_invite")

    active_count = ConversationParticipant.objects.filter(
        conversation=conversation,
        left_at__isnull=True,
    ).count()
    existing = ConversationParticipant.objects.filter(conversation=conversation, user=user).first()
    if existing and existing.left_at is None:
        return conversation
    if active_count >= MAX_GROUP_MEMBERS:
        raise DomainError(f"Le groupe a atteint la limite de {MAX_GROUP_MEMBERS} membres.")

    if conversation.require_join_approval:
        GroupJoinRequest.objects.update_or_create(
            conversation=conversation,
            user=user,
            defaults={"status": JoinRequestStatus.PENDING},
        )
        return conversation

    if existing:
        existing.left_at = None
        existing.role = ParticipantRole.MEMBER
        existing.save(update_fields=["left_at", "role"])
    else:
        ConversationParticipant.objects.create(
            conversation=conversation,
            user=user,
            role=ParticipantRole.MEMBER,
        )
    return conversation


@transaction.atomic
def revoke_group_invite_token(conversation: Conversation, actor: User) -> None:
    """Révoque le lien d'invitation d'un groupe en 1 clic (admin uniquement)."""
    _assert_group_admin(conversation, actor)
    conversation.invite_token = None
    conversation.invite_expires_at = None
    conversation.save(update_fields=["invite_token", "invite_expires_at"])


@transaction.atomic
def review_group_join_request(conversation: Conversation, actor: User, request_id, *, approve: bool) -> GroupJoinRequest:
    """Approuve ou rejette une demande d'entrée sur lien d'invitation d'un groupe privé."""
    _assert_group_admin(conversation, actor)
    req = GroupJoinRequest.objects.select_related("user").filter(pk=request_id, conversation=conversation).first()
    if req is None:
        raise NotFoundError("Demande d'entrée introuvable.")

    req.status = JoinRequestStatus.APPROVED if approve else JoinRequestStatus.REJECTED
    req.reviewed_by = actor
    req.save(update_fields=["status", "reviewed_by"])
    if approve:
        ConversationParticipant.objects.update_or_create(
            conversation=conversation,
            user=req.user,
            defaults={"role": ParticipantRole.MEMBER, "left_at": None},
        )
    return req
