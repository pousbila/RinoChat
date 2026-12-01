"""Tests des conversations 1-to-1, anti-IDOR, sourdine et recherche."""

import pytest
from django.test import Client
from django.urls import reverse

from accounts.models import User
from chat.services.conversation import (
    get_or_create_direct_conversation,
    get_user_conversation,
    mute_conversation,
)
from chat.services.message import send_message
from chat.services.search import search_messages
from core.exceptions import BlockedUserError, NotFoundError
from moderation.services.blocking import block_user


@pytest.fixture
def trio(db):
    a = User.objects.create_user(username="a@ex.com", email="a@ex.com", password="MotDePasse1", display_name="Alice A", is_email_verified=True)
    b = User.objects.create_user(username="b@ex.com", email="b@ex.com", password="MotDePasse1", display_name="Bob B", is_email_verified=True)
    c = User.objects.create_user(username="c@ex.com", email="c@ex.com", password="MotDePasse1", display_name="Charlie C", is_email_verified=True)
    return a, b, c


def test_direct_conversation_idempotente_dans_les_deux_sens(trio):
    a, b, _ = trio
    c1 = get_or_create_direct_conversation(a, b)
    c2 = get_or_create_direct_conversation(b, a)
    assert c1.id == c2.id


def test_direct_conversation_bloquee_interdite(trio):
    a, b, _ = trio
    block_user(a, b)
    with pytest.raises(BlockedUserError):
        get_or_create_direct_conversation(a, b)


def test_anti_idor_empeche_acces_tiers(trio):
    a, b, c = trio
    conv = get_or_create_direct_conversation(a, b)
    with pytest.raises(NotFoundError):
        get_user_conversation(c, conv.id)

    client = Client()
    client.force_login(c)
    assert client.get(reverse("chat:conversation-detail", kwargs={"conversation_id": conv.id})).status_code == 404


def test_sourdine_et_recherche_filtree_par_utilisateur(trio):
    a, b, c = trio
    conv = get_or_create_direct_conversation(a, b)
    send_message(conv, a, content="Rendez-vous demain pour le projet RinoChat")

    participant = mute_conversation(a, conv, "8h")
    assert participant.muted_until is not None
    participant = mute_conversation(a, conv, "off")
    assert participant.muted_until is None

    assert search_messages(b, "RinoChat").count() == 1
    assert search_messages(c, "RinoChat").count() == 0

    client = Client()
    client.force_login(b)
    res = client.get(reverse("chat:message-search"), {"q": "RinoChat"})
    assert res.status_code == 200
    assert len(res.json()["results"]) == 1


def test_suggestions_contacts_basees_sur_le_graphe_et_exclut_inconnus_et_bloques(trio):
    from chat.services.conversation import suggest_contacts_for_user

    a, b, c = trio
    stranger = User.objects.create_user(
        username="stranger@ex.com", email="stranger@ex.com", password="MotDePasse1", display_name="Inconnu Total", is_email_verified=True
    )
    # a <-> b et b <-> c => c est ami d'ami (2e degré) de a ; stranger n'a aucun lien
    get_or_create_direct_conversation(a, b)
    get_or_create_direct_conversation(b, c)

    suggestions = suggest_contacts_for_user(a)
    suggested_ids = [item["user"].id for item in suggestions]
    assert c.id in suggested_ids
    assert b.id in suggested_ids
    assert stranger.id not in suggested_ids

    # Si a bloque c, c disparaît immédiatement des suggestions
    block_user(a, c)
    suggested_after_block = [item["user"].id for item in suggest_contacts_for_user(a)]
    assert c.id not in suggested_after_block
