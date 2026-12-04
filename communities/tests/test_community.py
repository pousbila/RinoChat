"""Tests des communautés (création, découverte, adhésion publique/privée, API & HTML)."""

import pytest
from django.test import Client
from django.urls import reverse

from accounts.models import User
from communities.services.community import (
    approve_member,
    create_community,
    discover_communities,
    join_community,
)
from core.enums import CommunityCategory, CommunityVisibility, MembershipStatus


@pytest.fixture
def comm_users(db):
    owner = User.objects.create_user(username="co@ex.com", email="co@ex.com", password="MotDePasse1", display_name="Owner C", is_email_verified=True)
    joiner = User.objects.create_user(username="cj@ex.com", email="cj@ex.com", password="MotDePasse1", display_name="Joiner C", is_email_verified=True)
    return owner, joiner


def test_communaute_publique_et_privee(comm_users):
    owner, joiner = comm_users
    pub = create_community(owner, name="Python Burkina", description="Dev Python", category=CommunityCategory.TECH)
    priv = create_community(
        owner,
        name="Club Privé",
        description="Sur validation",
        visibility=CommunityVisibility.PRIVATE,
    )

    assert discover_communities(category=CommunityCategory.TECH).count() == 1

    m_pub = join_community(pub, joiner)
    assert m_pub.membership_status == MembershipStatus.ACTIVE

    m_priv = join_community(priv, joiner)
    assert m_priv.membership_status == MembershipStatus.PENDING

    approved = approve_member(priv, owner, joiner)
    assert approved.membership_status == MembershipStatus.ACTIVE


def test_communautes_api_et_page_decouverte(comm_users):
    owner, joiner = comm_users
    client = Client()
    client.force_login(owner)
    res = client.post(
        reverse("communities:community-list"),
        data={"name": "Musique Live", "description": "Partage musical", "category": "music", "visibility": "public"},
        content_type="application/json",
    )
    assert res.status_code == 201
    comm_id = res.json()["id"]

    client.force_login(joiner)
    assert client.post(reverse("communities:community-join", kwargs={"community_id": comm_id})).status_code == 201
    assert client.get(reverse("communities:community-page")).status_code == 200


def test_page_html_moderation_communaute_privee(comm_users):
    """Le propriétaire approuve une demande en attente depuis la page membres HTML."""
    owner, joiner = comm_users
    priv = create_community(
        owner,
        name="Cercle Privé V1",
        description="Validation modérateur",
        visibility=CommunityVisibility.PRIVATE,
    )
    join_community(priv, joiner)

    client = Client()
    client.force_login(owner)
    url = reverse("communities:community-members-page", kwargs={"community_id": priv.id})
    html = client.get(url).content.decode()
    assert "Demandes en attente" in html
    assert "Joiner C" in html

    res = client.post(url, {"action": "approve", "user_id": str(joiner.id)})
    assert res.status_code == 302
    assert priv.members.get(user=joiner).membership_status == MembershipStatus.ACTIVE
