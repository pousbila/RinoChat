"""Tests des groupes privés (création, membres, rôles, épinglage, lien d'invitation)."""

import pytest
from django.test import Client
from django.urls import reverse

from accounts.models import User
from chat.services.conversation import get_or_create_direct_conversation
from chat.services.group import (
    add_group_member,
    create_group,
    generate_group_invite_token,
    join_group_by_token,
    pin_message,
    remove_group_member,
    update_member_role,
)
from chat.services.message import send_message
from core.enums import ParticipantRole
from core.exceptions import BlockedUserError, PermissionDeniedError
from moderation.services.blocking import block_user


@pytest.fixture
def group_users(db):
    admin = User.objects.create_user(username="ga@ex.com", email="ga@ex.com", password="MotDePasse1", display_name="Admin G", is_email_verified=True)
    member = User.objects.create_user(username="gm@ex.com", email="gm@ex.com", password="MotDePasse1", display_name="Member G", is_email_verified=True)
    outsider = User.objects.create_user(username="go@ex.com", email="go@ex.com", password="MotDePasse1", display_name="Outsider G", is_email_verified=True)
    return admin, member, outsider


def test_cycle_vie_groupe_roles_epinglage_et_invitation(group_users):
    admin, member, outsider = group_users
    get_or_create_direct_conversation(admin, member)

    group = create_group(admin, name="Famille", member_ids=[member.id])
    msg = send_message(group, admin, content="Bienvenue !")

    # Membre simple ne peut pas épingler
    with pytest.raises(PermissionDeniedError):
        pin_message(group, member, msg)

    # Admin peut épingler
    pin_message(group, admin, msg)
    group.refresh_from_db()
    assert group.pinned_message_id == msg.id

    # Promotion + lien d'invitation 7 jours
    p = update_member_role(group, admin, member, ParticipantRole.ADMIN)
    assert p.role == ParticipantRole.ADMIN

    token = generate_group_invite_token(group, admin)
    joined = join_group_by_token(outsider, token)
    assert joined.id == group.id

    # Retrait d'un membre empêche d'envoyer de nouveaux messages
    remove_group_member(group, admin, outsider)
    with pytest.raises(PermissionDeniedError):
        send_message(group, outsider, content="Je suis retiré")


def test_ajout_membre_bloque_refuse_et_vues_api_html(group_users):
    admin, member, outsider = group_users
    group = create_group(admin, name="Équipe")
    block_user(outsider, admin)
    with pytest.raises(BlockedUserError):
        add_group_member(group, admin, outsider)

    client = Client()
    client.force_login(admin)
    res_api = client.post(
        reverse("chat:group-api-list"),
        data={"name": "Tech Team", "member_ids": [str(member.id)]},
        content_type="application/json",
    )
    assert res_api.status_code == 201
    assert client.get(reverse("chat:group-list")).status_code == 200


def test_page_html_membres_groupe_et_lien_invitation(group_users):
    """L'admin génère un lien 7 jours depuis la page membres, et un tiers rejoint via le lien."""
    admin, _, outsider = group_users
    group = create_group(admin, name="Projet V1")

    client = Client()
    client.force_login(admin)
    members_url = reverse("chat:group-members", kwargs={"conversation_id": group.id})
    assert client.get(members_url).status_code == 200

    res_inv = client.post(members_url, {"action": "generate_invite"})
    assert res_inv.status_code == 302
    group.refresh_from_db()
    assert group.invite_token is not None

    # Outsider clique sur le lien HTML d'invitation
    client.force_login(outsider)
    res_join = client.get(reverse("chat:group-join-page", kwargs={"token": group.invite_token}))
    assert res_join.status_code == 302
    assert f"/chat/?c={group.id}" in res_join["Location"]
