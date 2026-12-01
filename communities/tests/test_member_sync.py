"""Tests de synchronisation CommunityMember <-> ConversationParticipant."""

import pytest

from accounts.models import User
from chat.models import ConversationParticipant
from communities.services.community import (
    create_community,
    join_community,
    remove_or_ban_member,
    update_community_member_role,
)
from core.enums import CommunityRole
from core.exceptions import PermissionDeniedError


def test_sync_role_et_bannissement_revoque_canal_general(db):
    owner = User.objects.create_user(username="so@ex.com", email="so@ex.com", password="MotDePasse1", display_name="Sync Owner", is_email_verified=True)
    user = User.objects.create_user(username="su@ex.com", email="su@ex.com", password="MotDePasse1", display_name="Sync User", is_email_verified=True)

    comm = create_community(owner, name="Sync Space", description="Canal général")
    join_community(comm, user)

    participant = ConversationParticipant.objects.get(conversation=comm.conversation, user=user)
    assert participant.role == CommunityRole.MEMBER
    assert participant.left_at is None

    update_community_member_role(comm, owner, user, CommunityRole.MODERATOR)
    participant.refresh_from_db()
    assert participant.role == CommunityRole.MODERATOR

    remove_or_ban_member(comm, owner, user, ban=True)
    participant.refresh_from_db()
    assert participant.left_at is not None

    with pytest.raises(PermissionDeniedError):
        join_community(comm, user)
