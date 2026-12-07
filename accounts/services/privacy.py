"""Services métier de confidentialité active et de formatage de présence (V2.0)."""

from datetime import timedelta

from django.utils import timezone

from accounts.models import User
from core.enums import PrivacyLevel
from moderation.services.blocking import is_blocked_between


def _get_settings(user: User):
    return getattr(user, "settings", None)


def _are_contacts(user_a: User, user_b: User) -> bool:
    if user_a.pk == user_b.pk:
        return True
    from chat.services.conversation import get_contact_ids

    return user_b.pk in get_contact_ids(user_a)


def _check_privacy_level(viewer: User, target: User, level: str) -> bool:
    if viewer.pk == target.pk:
        return True
    if is_blocked_between(viewer, target):
        return False
    if level == PrivacyLevel.EVERYONE:
        return True
    if level == PrivacyLevel.NOBODY:
        return False
    return _are_contacts(viewer, target)


def can_see_online(viewer: User, target: User) -> bool:
    """Indique si `viewer` est autorisé à voir le statut en ligne de `target`."""
    target_settings = _get_settings(target)
    level = target_settings.privacy_online if target_settings else PrivacyLevel.CONTACTS
    return _check_privacy_level(viewer, target, level)


def can_see_last_seen(viewer: User, target: User) -> bool:
    """Indique si `viewer` est autorisé à voir l'heure de dernière connexion de `target`."""
    target_settings = _get_settings(target)
    level = target_settings.privacy_last_seen if target_settings else PrivacyLevel.CONTACTS
    return _check_privacy_level(viewer, target, level)


def can_see_avatar(viewer: User, target: User) -> bool:
    """Indique si `viewer` est autorisé à voir la photo de profil de `target`."""
    target_settings = _get_settings(target)
    level = target_settings.privacy_avatar if target_settings else PrivacyLevel.EVERYONE
    return _check_privacy_level(viewer, target, level)


def can_call_user(caller: User, callee: User) -> bool:
    """Indique si `caller` est autorisé à initier un appel WebRTC vers `callee`."""
    target_settings = _get_settings(callee)
    level = target_settings.privacy_calls if target_settings else PrivacyLevel.CONTACTS
    return _check_privacy_level(caller, callee, level)


def can_exchange_read_receipts(user_a: User, user_b: User) -> bool:
    """Réciprocité WhatsApp : les accusés de lecture 🟢 requièrent l'accord des deux parties."""
    if user_a.pk == user_b.pk:
        return True
    sa = _get_settings(user_a)
    sb = _get_settings(user_b)
    a_ok = sa.read_receipts_enabled if sa else True
    b_ok = sb.read_receipts_enabled if sb else True
    return bool(a_ok and b_ok)


def format_presence_label(viewer: User, target: User) -> str:
    """Formate 'En ligne', 'Vu aujourd'hui à HH:MM', 'Vu hier à HH:MM' ou '' selon confidentialité."""
    if target.is_online and can_see_online(viewer, target):
        return "En ligne"

    if not target.last_seen_at or not can_see_last_seen(viewer, target):
        return ""

    now = timezone.localtime(timezone.now())
    seen = timezone.localtime(target.last_seen_at)
    hhmm = seen.strftime("%H:%M")

    if seen.date() == now.date():
        return f"Vu aujourd'hui à {hhmm}"
    if seen.date() == (now - timedelta(days=1)).date():
        return f"Vu hier à {hhmm}"
    return f"Vu le {seen.strftime('%d/%m')} à {hhmm}"
