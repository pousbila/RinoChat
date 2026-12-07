"""Tests complets V2.1/V2.2 : sous-canaux communauté, mode lent, signalements/audit et statuts V2."""

import pytest
from django.test import Client
from django.urls import reverse

from accounts.models import User
from chat.services.conversation import get_or_create_direct_conversation
from chat.services.message import send_message
from communities.services.channels import (
    create_community_channel,
    list_community_channels,
    set_channel_slow_mode,
)
from communities.services.community import create_community, join_community
from core.enums import (
    CommunityCategory,
    CommunityVisibility,
    PlatformRole,
    ReportReason,
    ReportStatus,
    StatusPrivacyMode,
    StatusType,
)
from core.exceptions import DomainError, PermissionDeniedError
from moderation.models import ModerationAuditLog
from moderation.services.reports import create_report, list_reports_for_moderator, resolve_report
from statuses.services.status import (
    can_view_status,
    create_status,
    delete_status,
    reply_to_status,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def comm_users():
    owner = User.objects.create_user(
        username="c_owner",
        email="c_owner@rinochat.local",
        password="Password123!",
        display_name="Owner",
        is_email_verified=True,
        platform_role=PlatformRole.PLATFORM_MODERATOR,
    )
    member = User.objects.create_user(
        username="c_member",
        email="c_member@rinochat.local",
        password="Password123!",
        display_name="Member",
        is_email_verified=True,
    )
    other = User.objects.create_user(
        username="c_other",
        email="c_other@rinochat.local",
        password="Password123!",
        display_name="Other",
        is_email_verified=True,
    )
    return owner, member, other


def test_community_subchannels_readonly_and_slow_mode(comm_users):
    """Sous-canaux (#annonces en lecture seule + #entraide mode lent) et journal d'audit."""
    owner, member, _ = comm_users
    comm = create_community(
        owner,
        name="Tech Burkina",
        description="Communauté dev",
        category=CommunityCategory.TECH,
        visibility=CommunityVisibility.PUBLIC,
    )
    join_community(comm, member)

    annonces = create_community_channel(comm, owner, name="annonces", is_readonly=True)
    entraide = create_community_channel(comm, owner, name="entraide", is_readonly=False, slow_mode_seconds=30)
    assert len(list_community_channels(comm)) == 3

    # Membre bloqué sur #annonces en lecture seule
    with pytest.raises(PermissionDeniedError):
        send_message(annonces, member, content="Je teste")
    # Owner autorisé
    assert send_message(annonces, owner, content="Annonce officielle").id is not None

    # Mode lent sur #entraide : 1er message OK, 2e immédiat bloqué pour un membre
    send_message(entraide, member, content="Question 1")
    with pytest.raises(DomainError):
        send_message(entraide, member, content="Question 2 trop rapide")

    set_channel_slow_mode(entraide, owner, 0)
    assert send_message(entraide, member, content="Question 2 après reset").id is not None


def test_moderation_reports_and_audit_log(comm_users):
    """Signalement d'un message, file modération et résolution tracée dans ModerationAuditLog."""
    owner, member, other = comm_users
    conv = get_or_create_direct_conversation(member, other)
    bad_msg = send_message(conv, other, content="Spam pub")

    report = create_report(member, reason=ReportReason.SPAM, details="Publicité non sollicitée", reported_message=bad_msg)
    assert list_reports_for_moderator(owner).filter(pk=report.id).exists()

    resolved = resolve_report(owner, report.id, new_status=ReportStatus.RESOLVED, note="Avertissement envoyé")
    assert resolved.status == ReportStatus.RESOLVED
    assert ModerationAuditLog.objects.filter(action="report.resolved", target_id=str(report.id)).exists()

    client = Client()
    client.force_login(owner)
    assert client.get(reverse("moderation:reports-page")).status_code == 200


def test_statuses_v2_granular_privacy_reply_and_manual_delete(comm_users):
    """Confidentialité granulaire par statut, réponse privée directe, durée vidéo ≤ 30s et suppression manuelle."""
    owner, member, other = comm_users
    get_or_create_direct_conversation(owner, member)
    get_or_create_direct_conversation(owner, other)

    # Partager uniquement avec member
    st_only = create_status(
        owner,
        status_type=StatusType.TEXT,
        content="Privé pour Member",
        privacy_mode=StatusPrivacyMode.ONLY_SHARE_WITH,
        allowed_user_ids=[member.id],
    )
    assert can_view_status(member, st_only) is True
    assert can_view_status(other, st_only) is False

    # Mes contacts sauf other
    st_exc = create_status(
        owner,
        status_type=StatusType.TEXT,
        content="Sauf Other",
        privacy_mode=StatusPrivacyMode.CONTACTS_EXCEPT,
        excluded_user_ids=[other.id],
    )
    assert can_view_status(member, st_exc) is True
    assert can_view_status(other, st_exc) is False

    # Durée vidéo > 30s refusée
    with pytest.raises(DomainError):
        create_status(owner, status_type=StatusType.TEXT, content="Test", duration_seconds=45)

    # Réponse directe à un statut -> message privé
    dm = reply_to_status(member, st_only.id, "Super statut 🔥")
    assert "Super statut 🔥" in dm.content

    # Suppression manuelle avant 24h
    assert delete_status(owner, st_only.id) is True
