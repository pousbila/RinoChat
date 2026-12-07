"""Tests complets V2.3 : 2FA TOTP, Chat Lock, sessions appareils, RGPD ZIP, Bots, JWT API v1, OpenAPI & PWA."""

import io
import zipfile

import pyotp
import pytest
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import User
from accounts.services.profile import update_profile
from accounts.services.security import (
    authenticate_bot_token,
    build_gdpr_export_zip,
    create_bot_webhook,
    disable_chat_lock,
    disable_totp,
    enable_totp,
    list_active_sessions,
    register_device_session,
    revoke_device_session,
    set_chat_lock_pin,
    setup_totp,
    verify_chat_lock_pin,
    verify_totp_or_backup,
)
from chat.services.conversation import get_or_create_direct_conversation
from chat.services.interactions import toggle_conversation_lock

pytestmark = pytest.mark.django_db


@pytest.fixture
def sec_user():
    return User.objects.create_user(
        username="sec_alice",
        email="sec_alice@rinochat.local",
        password="StrongPassword123!",
        display_name="Alice Sec",
        is_email_verified=True,
    )


def test_2fa_totp_chat_lock_sessions_and_gdpr_zip(sec_user):
    """Cycle complet 2FA TOTP + codes de secours, Chat Lock PIN, révocation de session et export RGPD ZIP."""
    # 2FA TOTP
    setup = setup_totp(sec_user)
    assert "<svg" in setup["qr_svg"]
    code = pyotp.TOTP(setup["secret"]).now()
    backup_codes = enable_totp(sec_user, code)
    assert len(backup_codes) == 8
    assert verify_totp_or_backup(sec_user, backup_codes[0]) is True
    assert verify_totp_or_backup(sec_user, backup_codes[0]) is False  # usage unique
    disable_totp(sec_user)
    assert sec_user.settings.two_factor_enabled is False

    # Chat Lock PIN
    set_chat_lock_pin(sec_user, "4829")
    assert verify_chat_lock_pin(sec_user, "4829") is True
    assert verify_chat_lock_pin(sec_user, "0000") is False

    peer = User.objects.create_user(
        username="sec_peer",
        email="sec_peer@rinochat.local",
        password="StrongPassword123!",
        display_name="Peer Sec",
        is_email_verified=True,
    )
    conv = get_or_create_direct_conversation(sec_user, peer)
    assert toggle_conversation_lock(sec_user, conv.id) is True
    disable_chat_lock(sec_user)

    # Appareils & sessions actives
    sess = register_device_session(sec_user, "sess-key-abc", "Chrome Windows", "127.0.0.1")
    assert list_active_sessions(sec_user).count() == 1
    revoke_device_session(sec_user, sess.id)
    assert list_active_sessions(sec_user).count() == 0

    # Export RGPD ZIP
    raw_zip = build_gdpr_export_zip(sec_user)
    with zipfile.ZipFile(io.BytesIO(raw_zip), "r") as zf:
        names = set(zf.namelist())
        assert {"profile.json", "settings.json", "messages.json", "conversations.json"}.issubset(names)

    # Pages HTML Sécurité + QR Code Profil + Téléchargement RGPD
    update_profile(sec_user, handle="alice_sec")
    client = Client()
    client.force_login(sec_user)
    assert client.get(reverse("accounts:security")).status_code == 200
    profile_res = client.get(reverse("accounts:profile"))
    assert "<svg" in profile_res.content.decode()
    gdpr_res = client.get(reverse("accounts:gdpr-export"))
    assert gdpr_res.status_code == 200
    assert gdpr_res["Content-Type"] == "application/zip"


def test_jwt_api_v1_bots_openapi_pwa_and_periodic_tasks(sec_user):
    """Vérifie JWT /api/v1/auth/token/, Bots X-Bot-Token, OpenAPI/Swagger, PWA et Celery Beat setup."""
    api = APIClient()

    # JWT obtain -> Bearer access -> refresh -> blacklist logout
    tok_res = api.post(
        "/api/v1/auth/token/",
        {"username": sec_user.username, "password": "StrongPassword123!"},
        format="json",
    )
    assert tok_res.status_code == 200
    access = tok_res.data["access"]
    refresh = tok_res.data["refresh"]

    api.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    conv_res = api.get("/api/v1/chat/conversations/")
    assert conv_res.status_code == 200

    logout_res = api.post("/api/v1/auth/token/logout/", {"refresh": refresh}, format="json")
    assert logout_res.status_code == 200

    # Bot creation & authenticated bot message sending
    bot, raw_token = create_bot_webhook(sec_user, "NotifyBot", "https://example.com/hook")
    assert authenticate_bot_token(raw_token).pk == bot.bot_user_id
    assert authenticate_bot_token("rcbot_invalid") is None

    conv = get_or_create_direct_conversation(sec_user, bot.bot_user)
    bot_api = APIClient()
    bot_res = bot_api.post(
        "/api/v1/bots/send/",
        {"conversation_id": str(conv.id), "content": "Hello depuis le bot !"},
        format="json",
        HTTP_X_BOT_TOKEN=raw_token,
    )
    assert bot_res.status_code == 201
    assert bot_res.data["content"] == "Hello depuis le bot !"

    # OpenAPI 3 Schema + Swagger UI
    web = Client()
    web.force_login(sec_user)
    assert web.get("/api/schema/").status_code == 200
    assert web.get("/api/docs/").status_code == 200

    # PWA endpoints
    man = web.get("/manifest.json")
    assert man.status_code == 200
    assert man.json()["short_name"] == "RinoChat"
    sw = web.get("/sw.js")
    assert sw.status_code == 200
    assert sw["Service-Worker-Allowed"] == "/"
    assert web.get("/offline/").status_code == 200

    # Celery Beat periodic tasks setup
    call_command("setup_periodic_tasks")
    from django_celery_beat.models import PeriodicTask

    assert PeriodicTask.objects.filter(task="chat.dispatch_scheduled_messages").exists()
