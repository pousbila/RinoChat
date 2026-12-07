"""Services de sécurité V2.3 : 2FA TOTP, Chat Lock PIN, sessions appareils, export RGPD et Bots."""

import hashlib
import hmac
import io
import json
import secrets
import zipfile
from datetime import datetime

import pyotp
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.sessions.models import Session
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from accounts.models import BotWebhook, User, UserDeviceSession
from accounts.services.profile import get_user_settings
from core.services.qrcode_gen import generate_qr_svg


def _hash_secret(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


# ── 1. Double authentification (2FA TOTP) ────────────────────────────────────

@transaction.atomic
def setup_totp(user: User) -> dict:
    """Génère un secret TOTP, l'URI otpauth et le QR Code SVG prêt à scanner."""
    secret = pyotp.random_base32()
    user.totp_secret = secret
    user.save(update_fields=["totp_secret"])
    totp = pyotp.TOTP(secret)
    uri = totp.provisioning_uri(name=user.email, issuer_name="RinoChat")
    return {
        "secret": secret,
        "provisioning_uri": uri,
        "qr_svg": generate_qr_svg(uri),
    }


@transaction.atomic
def enable_totp(user: User, code: str) -> list[str]:
    """Vérifie le code TOTP initial, active la 2FA et retourne 8 codes de secours (affichés 1 seule fois)."""
    if not user.totp_secret:
        raise ValidationError({"code": "Veuillez d'abord initialiser la 2FA."})
    totp = pyotp.TOTP(user.totp_secret)
    if not totp.verify((code or "").strip(), valid_window=1):
        raise ValidationError({"code": "Code TOTP invalide ou expiré."})

    raw_codes = [f"{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}" for _ in range(8)]
    user.totp_backup_codes = [_hash_secret(c) for c in raw_codes]
    user.save(update_fields=["totp_backup_codes"])

    settings_obj = get_user_settings(user)
    settings_obj.two_factor_enabled = True
    settings_obj.save(update_fields=["two_factor_enabled", "updated_at"])
    user.settings = settings_obj
    return raw_codes


@transaction.atomic
def verify_totp_or_backup(user: User, code: str) -> bool:
    """Vérifie un code TOTP 6 chiffres ou consomme un code de secours en temps constant."""
    cleaned = (code or "").strip().upper()
    if not cleaned or not user.totp_secret:
        return False

    totp = pyotp.TOTP(user.totp_secret)
    if totp.verify(cleaned, valid_window=1):
        return True

    candidate_hash = _hash_secret(cleaned)
    stored = list(user.totp_backup_codes or [])
    for idx, hashed in enumerate(stored):
        if hmac.compare_digest(hashed, candidate_hash):
            stored.pop(idx)
            user.totp_backup_codes = stored
            user.save(update_fields=["totp_backup_codes"])
            return True
    return False


@transaction.atomic
def disable_totp(user: User) -> None:
    """Désactive la 2FA et efface secret + codes de secours."""
    user.totp_secret = None
    user.totp_backup_codes = []
    user.save(update_fields=["totp_secret", "totp_backup_codes"])
    settings_obj = get_user_settings(user)
    settings_obj.two_factor_enabled = False
    settings_obj.save(update_fields=["two_factor_enabled", "updated_at"])
    user.settings = settings_obj


# ── 2. Verrouillage des conversations (Chat Lock PIN) ───────────────────────

@transaction.atomic
def set_chat_lock_pin(user: User, pin: str) -> None:
    """Définit ou met à jour le code PIN (4 à 12 caractères) pour verrouiller des chats."""
    cleaned = (pin or "").strip()
    if len(cleaned) < 4 or len(cleaned) > 12:
        raise ValidationError({"pin": "Le code PIN doit contenir entre 4 et 12 caractères."})
    settings_obj = get_user_settings(user)
    settings_obj.chat_lock_pin_hash = make_password(cleaned)
    settings_obj.chat_lock_enabled = True
    settings_obj.save(update_fields=["chat_lock_pin_hash", "chat_lock_enabled", "updated_at"])
    user.settings = settings_obj


def verify_chat_lock_pin(user: User, pin: str) -> bool:
    """Vérifie le code PIN Chat Lock de l'utilisateur."""
    settings_obj = get_user_settings(user)
    if not settings_obj.chat_lock_enabled or not settings_obj.chat_lock_pin_hash:
        return True
    return check_password((pin or "").strip(), settings_obj.chat_lock_pin_hash)


@transaction.atomic
def disable_chat_lock(user: User) -> None:
    """Désactive le verrouillage de conversations et efface le hash du PIN."""
    settings_obj = get_user_settings(user)
    settings_obj.chat_lock_enabled = False
    settings_obj.chat_lock_pin_hash = None
    settings_obj.save(update_fields=["chat_lock_enabled", "chat_lock_pin_hash", "updated_at"])
    user.settings = settings_obj


# ── 3. Gestion des appareils & sessions actives ─────────────────────────────

def register_device_session(user: User, session_key: str, user_agent: str = "", ip_address: str | None = None) -> UserDeviceSession:
    """Enregistre ou rafraîchit une session appareil active."""
    label = (user_agent or "Navigateur Web").strip()[:120]
    obj, _ = UserDeviceSession.objects.update_or_create(
        user=user,
        session_key=session_key,
        defaults={"device_label": label, "ip_address": ip_address, "revoked_at": None},
    )
    return obj


def list_active_sessions(user: User):
    """Retourne les sessions appareils non révoquées de l'utilisateur."""
    return UserDeviceSession.objects.filter(user=user, revoked_at__isnull=True).order_by("-last_active_at")


@transaction.atomic
def revoke_device_session(user: User, device_session_id) -> UserDeviceSession:
    """Révoque une session appareil à distance et détruit la session Django associée."""
    obj = UserDeviceSession.objects.filter(id=device_session_id, user=user).first()
    if obj is None:
        raise PermissionDenied("Session introuvable.")
    obj.revoked_at = timezone.now()
    obj.save(update_fields=["revoked_at"])
    Session.objects.filter(session_key=obj.session_key).delete()
    return obj


# ── 4. Export RGPD (archive ZIP JSON complète) ──────────────────────────────

def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None


def build_gdpr_export_zip(user: User) -> bytes:
    """Génère une archive ZIP contenant toutes les données personnelles RGPD de l'utilisateur."""
    from chat.models import Conversation, Message
    from communities.models import CommunityMember
    from moderation.models import BlockedUser
    from statuses.models import Status

    settings_obj = get_user_settings(user)
    profile_data = {
        "id": str(user.id),
        "email": user.email,
        "handle": user.handle,
        "display_name": user.display_name,
        "bio": user.bio,
        "availability_status": user.availability_status,
        "status_message": user.status_message,
        "date_joined": _iso(user.date_joined),
        "last_seen_at": _iso(user.last_seen_at),
    }
    settings_data = {
        "theme": settings_obj.theme,
        "language": settings_obj.language,
        "font_family": settings_obj.font_family,
        "privacy_last_seen": settings_obj.privacy_last_seen,
        "privacy_online": settings_obj.privacy_online,
        "privacy_avatar": settings_obj.privacy_avatar,
        "privacy_calls": settings_obj.privacy_calls,
        "read_receipts_enabled": settings_obj.read_receipts_enabled,
        "two_factor_enabled": settings_obj.two_factor_enabled,
        "chat_wallpaper": settings_obj.chat_wallpaper,
    }
    conversations_data = [
        {"id": str(c.id), "type": c.type, "name": c.name, "created_at": _iso(c.created_at)}
        for c in Conversation.objects.for_user(user)
    ]
    messages_data = [
        {
            "id": str(m.id),
            "conversation_id": str(m.conversation_id),
            "content": m.content,
            "attachment_name": m.attachment_name,
            "created_at": _iso(m.created_at),
        }
        for m in Message.objects.filter(sender=user).order_by("-created_at")[:5000]
    ]
    statuses_data = [
        {"id": str(s.id), "type": s.type, "content": s.content, "created_at": _iso(s.created_at)}
        for s in Status.objects.filter(user=user).order_by("-created_at")
    ]
    communities_data = [
        {"community": m.community.name, "role": m.role, "status": m.membership_status, "joined_at": _iso(m.joined_at)}
        for m in CommunityMember.objects.filter(user=user).select_related("community")
    ]
    blocks_data = [
        {"blocked_email": b.blocked.email, "created_at": _iso(b.created_at)}
        for b in BlockedUser.objects.filter(blocker=user).select_related("blocked")
    ]

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("profile.json", json.dumps(profile_data, ensure_ascii=False, indent=2))
        zf.writestr("settings.json", json.dumps(settings_data, ensure_ascii=False, indent=2))
        zf.writestr("conversations.json", json.dumps(conversations_data, ensure_ascii=False, indent=2))
        zf.writestr("messages.json", json.dumps(messages_data, ensure_ascii=False, indent=2))
        zf.writestr("statuses.json", json.dumps(statuses_data, ensure_ascii=False, indent=2))
        zf.writestr("communities.json", json.dumps(communities_data, ensure_ascii=False, indent=2))
        zf.writestr("blocked_users.json", json.dumps(blocks_data, ensure_ascii=False, indent=2))
    return buf.getvalue()


# ── 5. Bots & Webhooks API ───────────────────────────────────────────────────

@transaction.atomic
def create_bot_webhook(owner: User, name: str, webhook_url: str = "") -> tuple[BotWebhook, str]:
    """Crée un compte Bot dédié et retourne `(BotWebhook, raw_token)` (affiché une seule fois)."""
    cleaned_name = (name or "").strip()
    if len(cleaned_name) < 2 or len(cleaned_name) > 40:
        raise ValidationError({"name": "Le nom du bot doit contenir entre 2 et 40 caractères."})

    raw_token = f"rcbot_{secrets.token_urlsafe(32)}"
    token_hash = _hash_secret(raw_token)
    slug = secrets.token_hex(4)
    bot_user = User.objects.create_user(
        username=f"bot_{slug}",
        email=f"bot_{slug}@bots.rinochat.local",
        password=secrets.token_urlsafe(24),
        display_name=cleaned_name,
        handle=f"bot_{slug}",
        is_email_verified=True,
        is_bot=True,
        bot_token_hash=token_hash,
    )
    bot = BotWebhook.objects.create(
        owner=owner,
        bot_user=bot_user,
        webhook_url=(webhook_url or "").strip(),
        token_prefix=raw_token[:12],
    )
    return bot, raw_token


def authenticate_bot_token(raw_token: str) -> User | None:
    """Authentifie un bot par son jeton en comparant le hash SHA-256 en temps constant."""
    if not raw_token or not raw_token.startswith("rcbot_"):
        return None
    candidate = _hash_secret(raw_token.strip())
    bot_user = User.objects.filter(is_bot=True, bot_token_hash=candidate, is_active=True).first()
    if bot_user and bot_user.bot_token_hash and hmac.compare_digest(bot_user.bot_token_hash, candidate):
        return bot_user
    return None
