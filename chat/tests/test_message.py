"""Tests des messages texte, pièces jointes sécurisées, pagination curseur et accusés."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse

from accounts.models import User
from chat.services.conversation import get_or_create_direct_conversation
from chat.services.message import mark_messages_delivered, mark_messages_read, send_message
from core.enums import MessageStatus
from core.exceptions import BlockedUserError, DomainError
from moderation.services.blocking import block_user

VALID_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


@pytest.fixture
def direct_setup(db):
    a = User.objects.create_user(username="m1@ex.com", email="m1@ex.com", password="MotDePasse1", display_name="Alice M", is_email_verified=True)
    b = User.objects.create_user(username="m2@ex.com", email="m2@ex.com", password="MotDePasse1", display_name="Bob M", is_email_verified=True)
    conv = get_or_create_direct_conversation(a, b)
    return a, b, conv


def test_envoi_message_texte_et_limites(direct_setup):
    a, b, conv = direct_setup
    msg = send_message(conv, a, content="Salut Bob !")
    assert msg.status == MessageStatus.SENT

    with pytest.raises(DomainError):
        send_message(conv, a, content="   ")

    with pytest.raises(DomainError):
        send_message(conv, a, content="x" * 4097)


def test_envoi_piece_jointe_valide_et_interdite(direct_setup, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    a, _, conv = direct_setup
    img = SimpleUploadedFile("capture.png", VALID_PNG, content_type="image/png")
    msg = send_message(conv, a, attachment=img)
    assert msg.attachment_mime == "image/png"
    assert msg.attachment_url is not None

    bad = SimpleUploadedFile("evil.html", b"<script>alert(1)</script>", content_type="text/html")
    with pytest.raises(DomainError):
        send_message(conv, a, attachment=bad)


def test_blocage_empeche_envoi_message_et_accuses_fonctionnent(direct_setup):
    a, b, conv = direct_setup
    m1 = send_message(conv, a, content="Premier")
    assert str(m1.id) in mark_messages_delivered(conv, b)
    m1.refresh_from_db()
    assert m1.status == MessageStatus.DELIVERED

    assert str(m1.id) in mark_messages_read(conv, b)
    m1.refresh_from_db()
    assert m1.status == MessageStatus.READ

    block_user(b, a)
    with pytest.raises(BlockedUserError):
        send_message(conv, a, content="Message bloqué")


def test_messages_api_envoi_pagination_et_resync_after_id(direct_setup):
    a, b, conv = direct_setup
    client = Client()
    client.force_login(a)
    url = reverse("chat:message-list", kwargs={"conversation_id": conv.id})

    r1 = client.post(url, data={"content": "Msg 1"}, content_type="application/json")
    assert r1.status_code == 201
    r2 = client.post(url, data={"content": "Msg 2"}, content_type="application/json")
    assert r2.status_code == 201

    res_list = client.get(url)
    assert res_list.status_code == 200
    assert len(res_list.json()["results"]) == 2

    res_sync = client.get(url, {"after_id": r1.json()["id"]})
    assert res_sync.status_code == 200
    assert len(res_sync.json()["results"]) == 1
    assert res_sync.json()["results"][0]["content"] == "Msg 2"
