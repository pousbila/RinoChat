"""Tests TDD V2.0 : Messages enregistrés, épinglage chats (max 5), archivage, brouillons, dossiers et @handle."""

import pytest
from django.test import Client
from django.urls import reverse

from accounts.models import User
from accounts.services.profile import update_profile
from chat.models import ConversationParticipant
from chat.services.conversation import (
    get_or_create_direct_conversation,
    get_or_create_saved_messages,
    list_user_conversations,
    save_draft,
    set_conversation_folder,
    toggle_archive_conversation,
    toggle_mark_unread,
    toggle_pin_conversation,
)
from chat.services.message import send_message
from core.enums import ConversationType
from core.exceptions import DomainError


@pytest.fixture
def org_users(db):
    me = User.objects.create_user(
        username="org_me@ex.com", email="org_me@ex.com", password="MotDePasse1", display_name="Moi V2", is_email_verified=True
    )
    peers = [
        User.objects.create_user(
            username=f"peer{i}@ex.com",
            email=f"peer{i}@ex.com",
            password="MotDePasse1",
            display_name=f"Peer {i}",
            is_email_verified=True,
        )
        for i in range(6)
    ]
    return me, peers


def test_messages_enregistres_idempotent_et_envoi_a_soi_meme(org_users):
    """L'espace Messages enregistrés est unique par utilisateur et permet d'envoyer des notes."""
    me, _ = org_users
    c1 = get_or_create_saved_messages(me)
    c2 = get_or_create_saved_messages(me)
    assert c1.id == c2.id
    assert c1.type == ConversationType.SAVED

    msg = send_message(c1, me, content="Ma note personnelle")
    assert msg.content == "Ma note personnelle"


def test_epinglage_conversations_limite_a_cinq_et_tri_en_tete(org_users):
    """On peut épingler jusqu'à 5 conversations ; la 6e est refusée ; les épinglées passent en tête."""
    me, peers = org_users
    convs = [get_or_create_direct_conversation(me, p) for p in peers]

    for c in convs[:5]:
        p = toggle_pin_conversation(me, c)
        assert p.is_pinned is True

    with pytest.raises(DomainError):
        toggle_pin_conversation(me, convs[5])

    # Désépingler la 1re libère une place
    p0 = toggle_pin_conversation(me, convs[0])
    assert p0.is_pinned is False
    p5 = toggle_pin_conversation(me, convs[5])
    assert p5.is_pinned is True

    ordered = list(list_user_conversations(me, conv_type=ConversationType.DIRECT))
    assert ordered[-1].id == convs[0].id


def test_archivage_marquer_non_lu_brouillon_et_dossier(org_users):
    """Teste archivage, marquage non-lu manuel, sauvegarde de brouillon et filtre par dossier."""
    me, peers = org_users
    conv = get_or_create_direct_conversation(me, peers[0])

    # Dossier personnalisé
    set_conversation_folder(me, conv, "Travail")
    assert list_user_conversations(me, folder="Travail").count() == 1
    assert list_user_conversations(me, folder="Famille").count() == 0

    # Brouillon
    save_draft(me, conv, "Texte pas encore envoyé")
    part = ConversationParticipant.objects.get(conversation=conv, user=me)
    assert part.draft_text == "Texte pas encore envoyé"

    # Marquer comme non lu
    toggle_mark_unread(me, conv, unread=True)
    part.refresh_from_db()
    assert part.marked_unread is True

    # Archiver masque de la liste principale, visible en archived=True
    toggle_archive_conversation(me, conv)
    assert list_user_conversations(me, conv_type=ConversationType.DIRECT).count() == 0
    assert list_user_conversations(me, conv_type=ConversationType.DIRECT, archived=True).count() == 1


def test_demarrer_chat_par_handle_et_api_draft(org_users):
    """On peut ouvrir un chat 1-to-1 via @handle et sauvegarder un brouillon via API."""
    me, peers = org_users
    peer = peers[0]
    update_profile(peer, handle="peer_zero")

    client = Client()
    client.force_login(me)
    res = client.post(reverse("chat-home"), {"action": "start_direct", "recipient_email": "@peer_zero"})
    assert res.status_code == 302
    assert "/chat/?c=" in res["Location"]

    conv = get_or_create_direct_conversation(me, peer)
    res_draft = client.patch(
        reverse("chat:conversation-draft", kwargs={"conversation_id": conv.id}),
        data={"draft_text": "Brouillon API"},
        content_type="application/json",
    )
    assert res_draft.status_code == 200
    assert res_draft.json()["draft_text"] == "Brouillon API"
