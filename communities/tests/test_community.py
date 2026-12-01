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
