"""Règles de visibilité des statuts V2 (contacts, blocage, confidentialité granulaire, masquage)."""

from django.db.models import Q, QuerySet
from django.utils import timezone

from accounts.models import User
from chat.services.conversation import get_contact_ids
from core.enums import StatusPrivacyMode, StatusVisibility
from moderation.services.blocking import get_blocked_user_ids, is_blocked_between
from statuses.models import Status, StatusExclusion


def can_view_status(viewer: User, status_obj: Status) -> bool:
    """Vérifie si `viewer` est autorisé à consulter `status_obj` (inclut confidentialité par statut)."""
    if status_obj.expires_at <= timezone.now():
        return False
    if status_obj.user_id == viewer.pk:
        return True
    if is_blocked_between(viewer, status_obj.user):
        return False

    author_settings = getattr(status_obj.user, "settings", None)
    if author_settings and author_settings.privacy_status_visibility == StatusVisibility.NOBODY:
        return False

    if StatusExclusion.objects.filter(user=viewer, excluded_user=status_obj.user).exists():
        return False
    if StatusExclusion.objects.filter(user=status_obj.user, excluded_user=viewer).exists():
        return False

    if viewer.pk not in get_contact_ids(status_obj.user):
        return False

    if status_obj.privacy_mode == StatusPrivacyMode.ONLY_SHARE_WITH:
        return status_obj.allowed_users.filter(pk=viewer.pk).exists()
    if status_obj.privacy_mode == StatusPrivacyMode.CONTACTS_EXCEPT:
        return not status_obj.excluded_users.filter(pk=viewer.pk).exists()
    return True


def list_visible_statuses(viewer: User) -> QuerySet[Status]:
    """Retourne les statuts actifs (< 24h) de l'utilisateur et de ses contacts autorisés."""
    contact_ids = get_contact_ids(viewer)
    blocked_ids = get_blocked_user_ids(viewer)
    hidden_by_me = set(
        StatusExclusion.objects.filter(user=viewer).values_list("excluded_user_id", flat=True)
    )
    hidden_from_me = set(
        StatusExclusion.objects.filter(excluded_user=viewer).values_list("user_id", flat=True)
    )

    allowed_authors = (contact_ids - blocked_ids - hidden_by_me - hidden_from_me) | {viewer.pk}
    return (
        Status.objects.filter(
            user_id__in=allowed_authors,
            expires_at__gt=timezone.now(),
        )
        .exclude(
            user__settings__privacy_status_visibility=StatusVisibility.NOBODY,
            user_id__in=(allowed_authors - {viewer.pk}),
        )
        .filter(
            Q(user=viewer)
            | Q(privacy_mode=StatusPrivacyMode.CONTACTS)
            | Q(privacy_mode=StatusPrivacyMode.ONLY_SHARE_WITH, allowed_users=viewer)
            | (Q(privacy_mode=StatusPrivacyMode.CONTACTS_EXCEPT) & ~Q(excluded_users=viewer))
        )
        .distinct()
        .select_related("user")
        .prefetch_related("views")
        .order_by("-created_at")
    )
