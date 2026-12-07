"""Tests complets V2.1 & V2.2 : interactions messages, vocaux, sondages, galerie, appels WebRTC, groupes, Markdown & OpenGraph."""

from datetime import timedelta

import pytest
from channels.testing import WebsocketCommunicator
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from accounts.services.profile import update_settings
from chat.call_consumer import CallSignalingConsumer
from chat.models import GroupJoinRequest, Message
from chat.services.calls import end_call, join_call, list_user_calls, start_call
from chat.services.conversation import get_or_create_direct_conversation
from chat.services.group import (
    create_group,
    generate_group_invite_token,
    join_group_by_token,
    review_group_join_request,
    revoke_group_invite_token,
)
from chat.services.interactions import (
    create_message_reminder,
    create_poll,
    delete_message_for_everyone,
    delete_message_for_me,
    edit_message,
    forward_message,
    get_conversation_media_gallery,
    list_starred_messages,
    open_view_once_media,
    search_messages_advanced,
    set_conversation_wallpaper,
    set_disappearing_timer,
    toggle_reaction,
    toggle_star_message,
    vote_poll,
)
from chat.services.message import list_messages, send_message
from chat.tasks import (
    dispatch_scheduled_messages_task,
    process_due_reminders_task,
    purge_expired_messages_task,
)
from core.enums import CallStatus, CallType, JoinRequestStatus, PrivacyLevel
from core.exceptions import DomainError, PermissionDeniedError
from core.services.link_preview import extract_first_url, is_safe_public_url, parse_opengraph_html
from core.services.markdown import render_message_markdown

pytestmark = pytest.mark.django_db


@pytest.fixture
def chat_users():
    alice = User.objects.create_user(
        username="v2_alice",
        email="v2_alice@rinochat.local",
        password="Password123!",
        display_name="Alice V2",
        is_email_verified=True,
    )
    bob = User.objects.create_user(
        username="v2_bob",
        email="v2_bob@rinochat.local",
        password="Password123!",
        display_name="Bob V2",
        is_email_verified=True,
    )
    carol = User.objects.create_user(
        username="v2_carol",
        email="v2_carol@rinochat.local",
        password="Password123!",
        display_name="Carol V2",
        is_email_verified=True,
    )
    return alice, bob, carol


def test_reactions_reply_edit_delete_forward_star(chat_users):
    """Vérifie réactions, réponse, édition (15 min), suppression locale/globale, transfert et favoris."""
    alice, bob, carol = chat_users
    conv_ab = get_or_create_direct_conversation(alice, bob)
    conv_ac = get_or_create_direct_conversation(alice, carol)

    m1 = send_message(conv_ab, alice, content="Premier message **gras**")
    m2 = send_message(conv_ab, bob, content="Réponse à Alice", reply_to_id=m1.id)
    assert m2.reply_to_id == m1.id

    # Réactions toggle
    r_add = toggle_reaction(bob, m1.id, "👍")
    assert r_add["added"] is True
    assert r_add["reactions"] == [{"emoji": "👍", "count": 1}]
    r_rem = toggle_reaction(bob, m1.id, "👍")
    assert r_rem["added"] is False

    # Édition autorisée dans la fenêtre 15 min
    edited = edit_message(alice, m1.id, "Message corrigé")
    assert edited.content == "Message corrigé"
    assert edited.edited_at is not None

    # Édition bloquée après 15 min
    Message.objects.filter(pk=m1.id).update(created_at=timezone.now() - timedelta(minutes=20))
    with pytest.raises(DomainError):
        edit_message(alice, m1.id, "Trop tard")

    # Favori
    assert toggle_star_message(alice, m1.id) is True
    assert list_starred_messages(alice).count() == 1

    # Transfert vers Carol
    fwd = forward_message(alice, m1.id, conv_ac.id)
    assert fwd.forwarded_from_id == m1.id
    assert fwd.conversation_id == conv_ac.id

    # Supprimer pour moi (masqué seulement pour Bob)
    delete_message_for_me(bob, m1.id)
    assert not list_messages(conv_ab, bob).filter(pk=m1.id).exists()
    assert list_messages(conv_ab, alice).filter(pk=m1.id).exists()

    # Supprimer pour tout le monde
    delete_message_for_everyone(alice, m1.id)
    m1.refresh_from_db()
    assert m1.deleted_for_everyone_at is not None
    assert m1.content is None


def test_voice_view_once_scheduled_disappearing_reminders(chat_users):
    """Vérifie vocaux WebM, vue unique, messages programmés, éphémères et rappels Celery."""
    alice, bob, _ = chat_users
    conv = get_or_create_direct_conversation(alice, bob)

    # Message vocal (EBML WebM audio)
    voice_file = SimpleUploadedFile("note.webm", b"\x1a\x45\xdf\xa3" + b"\x00" * 40, content_type="audio/webm")
    voice_msg = send_message(conv, alice, attachment=voice_file, is_voice=True, voice_duration_seconds=12)
    assert voice_msg.is_voice is True
    assert voice_msg.voice_duration_seconds == 12
    assert voice_msg.attachment_mime == "audio/webm"

    # Média Vue Unique (View Once)
    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 40
    vo_file = SimpleUploadedFile("secret.png", png_bytes, content_type="image/png")
    vo_msg = send_message(conv, alice, attachment=vo_file, is_view_once=True)
    opened = open_view_once_media(bob, vo_msg.id)
    assert opened["attachment_url"]
    with pytest.raises(DomainError):
        open_view_once_media(bob, vo_msg.id)

    # Message programmé (Celery dispatch)
    sched = send_message(conv, alice, content="Bonne année !", scheduled_for=timezone.now() + timedelta(minutes=10))
    assert sched.is_dispatched is False
    assert not list_messages(conv, bob).filter(pk=sched.id).exists()
    Message.objects.filter(pk=sched.id).update(scheduled_for=timezone.now() - timedelta(seconds=5))
    assert dispatch_scheduled_messages_task() == 1
    assert list_messages(conv, bob).filter(pk=sched.id).exists()

    # Messages éphémères + purge Celery
    set_disappearing_timer(alice, conv.id, 86400)
    conv.refresh_from_db()
    eph = send_message(conv, alice, content="Auto-destruction")
    assert eph.expires_at is not None
    Message.objects.filter(pk=eph.id).update(expires_at=timezone.now() - timedelta(seconds=10))
    assert purge_expired_messages_task() >= 1
    assert not Message.objects.filter(pk=eph.id).exists()

    # Rappel sur message + Celery
    rem = create_message_reminder(bob, voice_msg.id, timezone.now() + timedelta(hours=1), note="Réécouter")
    from chat.models import MessageReminder

    MessageReminder.objects.filter(pk=rem.id).update(remind_at=timezone.now() - timedelta(seconds=5))
    assert process_due_reminders_task() == 1


def test_polls_gallery_advanced_search_and_wallpaper(chat_users):
    """Vérifie sondages interactifs, galerie médias/liens, recherche avancée et fond d'écran."""
    alice, bob, _ = chat_users
    conv = get_or_create_direct_conversation(alice, bob)

    poll = create_poll(alice, conv.id, question="Date de sortie ?", options=["Lundi", "Mardi"], is_anonymous=True)
    opt0, opt1 = list(poll.options.all())
    res = vote_poll(bob, poll.id, opt0.id)
    assert res["total_votes"] == 1
    assert res["options"][0]["voters"] == []  # sondage anonyme

    # Choix unique : voter opt1 remplace opt0
    res2 = vote_poll(bob, poll.id, opt1.id)
    assert res2["total_votes"] == 1
    assert res2["options"][1]["votes"] == 1

    # Galerie & recherche avancée
    send_message(conv, alice, content="Regarde https://example.com/docs")
    gal = get_conversation_media_gallery(alice, conv.id)
    assert len(gal["links"]) == 1
    found = list(search_messages_advanced(alice, media_type="links", sender_id=alice.id))
    assert len(found) == 1

    updated_conv = set_conversation_wallpaper(alice, conv.id, "ocean")
    assert updated_conv.wallpaper == "ocean"


def test_calls_webrtc_privacy_and_group_approval(chat_users):
    """Vérifie appels WebRTC, confidentialité privacy_calls, page /calls/ et approbation d'entrée groupe."""
    alice, bob, carol = chat_users
    conv = get_or_create_direct_conversation(alice, bob)

    # Bob refuse les appels
    update_settings(bob, privacy_calls=PrivacyLevel.NOBODY)
    with pytest.raises(PermissionDeniedError):
        start_call(alice, conv.id, call_type=CallType.VIDEO)

    # Bob autorise ses contacts
    update_settings(bob, privacy_calls=PrivacyLevel.CONTACTS)
    call = start_call(alice, conv.id, call_type=CallType.AUDIO)
    join_call(bob, call.id)
    call.refresh_from_db()
    assert call.status == CallStatus.ONGOING
    end_call(alice, call.id)
    assert list_user_calls(bob).count() == 1

    # Page HTML /calls/
    client = Client()
    client.force_login(alice)
    assert client.get(reverse("calls-page")).status_code == 200

    # Groupe avec approbation d'entrée + révocation de lien
    grp = create_group(alice, name="Club Privé", member_ids=[bob.id])
    grp.require_join_approval = True
    grp.save(update_fields=["require_join_approval"])
    token = generate_group_invite_token(grp, alice)
    join_group_by_token(carol, token)
    req = GroupJoinRequest.objects.get(conversation=grp, user=carol)
    assert req.status == JoinRequestStatus.PENDING
    review_group_join_request(grp, alice, req.id, approve=True)
    req.refresh_from_db()
    assert req.status == JoinRequestStatus.APPROVED
    revoke_group_invite_token(grp, alice)
    grp.refresh_from_db()
    assert grp.invite_token is None


@pytest.mark.django_db(transaction=True)
@pytest.mark.asyncio
async def test_call_signaling_websocket_anti_idor():
    """Vérifie le consumer WebRTC /ws/call/<id>/ (refus non-membre 4403)."""
    from asgiref.sync import sync_to_async

    alice = await sync_to_async(User.objects.create_user)(
        username="ws_call_a", email="ws_call_a@rinochat.local", password="Password123!", display_name="WS A", is_email_verified=True
    )
    bob = await sync_to_async(User.objects.create_user)(
        username="ws_call_b", email="ws_call_b@rinochat.local", password="Password123!", display_name="WS B", is_email_verified=True
    )
    carol = await sync_to_async(User.objects.create_user)(
        username="ws_call_c", email="ws_call_c@rinochat.local", password="Password123!", display_name="WS C", is_email_verified=True
    )
    conv = await sync_to_async(get_or_create_direct_conversation)(alice, bob)

    # Carol non-membre -> rejetée
    comm_carol = WebsocketCommunicator(CallSignalingConsumer.as_asgi(), f"/ws/call/{conv.id}/")
    comm_carol.scope["user"] = carol
    comm_carol.scope["url_route"] = {"kwargs": {"conversation_id": str(conv.id)}}
    connected, code = await comm_carol.connect()
    assert connected is False
    assert code == 4403

    # Alice membre -> acceptée
    comm_alice = WebsocketCommunicator(CallSignalingConsumer.as_asgi(), f"/ws/call/{conv.id}/")
    comm_alice.scope["user"] = alice
    comm_alice.scope["url_route"] = {"kwargs": {"conversation_id": str(conv.id)}}
    connected_a, _ = await comm_alice.connect()
    assert connected_a is True
    await comm_alice.disconnect()


def test_markdown_anti_xss_and_opengraph_anti_ssrf():
    """Vérifie le nettoyage XSS (nh3) du Markdown et le blocage anti-SSRF des aperçus OpenGraph."""
    html = render_message_markdown("**Salut** ~~vieux~~ `code` <script>alert(1)</script>")
    assert "<strong>Salut</strong>" in html
    assert "<s>vieux</s>" in html
    assert "<code>code</code>" in html
    assert "<script>" not in html

    assert extract_first_url("Voir https://example.com/test.") == "https://example.com/test"
    assert is_safe_public_url("http://127.0.0.1:8000/admin") is False
    assert is_safe_public_url("http://localhost/secret") is False
    assert is_safe_public_url("ftp://example.com") is False

    og = parse_opengraph_html(
        '<html><head><meta property="og:title" content="RinoChat"><meta property="og:description" content="Rapide"></head></html>',
        "https://example.com",
    )
    assert og["title"] == "RinoChat"
    assert og["description"] == "Rapide"
