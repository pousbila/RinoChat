"""Services métier des statuts éphémères 24h, vues, exclusions et nettoyage Celery."""

import logging
from datetime import timedelta
from typing import Any

from django.core.exceptions import ValidationError
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from accounts.models import User
from core.enums import StatusPrivacyMode, StatusType
from core.exceptions import DomainError, PermissionDeniedError
from core.validators import (
    MAX_STATUS_IMAGE_BYTES,
    MAX_STATUS_VIDEO_BYTES,
    STATUS_IMAGE_MIMES,
    STATUS_VIDEO_MIMES,
    build_uuid_storage_path,
    validate_uploaded_file,
)
from statuses.models import Status, StatusExclusion, StatusView
from statuses.services.visibility import can_view_status, list_visible_statuses

logger = logging.getLogger(__name__)
STATUS_TTL_HOURS = 24
MAX_STATUS_TEXT_LENGTH = 700


@transaction.atomic
def create_status(
    user: User,
    *,
    status_type: str = StatusType.TEXT,
    content: str | None = None,
    media_file: Any = None,
    background_color: str | None = None,
    duration_seconds: int | None = None,
    privacy_mode: str = StatusPrivacyMode.CONTACTS,
    allowed_user_ids: list | None = None,
    excluded_user_ids: list | None = None,
) -> Status:
    """Publie un statut texte (≤ 700 car.), image (≤ 10 Mo) ou vidéo (≤ 50 Mo / 30s) valable 24h."""
    if status_type not in StatusType.values:
        raise DomainError("Type de statut invalide (text, image ou video).")
    if privacy_mode not in StatusPrivacyMode.values:
        raise DomainError("Mode de confidentialité de statut invalide.")
    if duration_seconds is not None and (duration_seconds < 1 or duration_seconds > 30):
        raise DomainError("La durée d'un statut vidéo ne peut pas dépasser 30 secondes.")

    cleaned_content = (content or "").strip()
    media_url = None
    storage_path = None

    if status_type == StatusType.TEXT:
        if not cleaned_content:
            raise DomainError("Le contenu texte est obligatoire pour un statut texte.")
        if len(cleaned_content) > MAX_STATUS_TEXT_LENGTH:
            raise DomainError(f"Un statut texte ne peut pas dépasser {MAX_STATUS_TEXT_LENGTH} caractères.")
    else:
        if media_file is None:
            raise DomainError("Un fichier média est requis pour un statut image ou vidéo.")
        allowed = STATUS_IMAGE_MIMES if status_type == StatusType.IMAGE else STATUS_VIDEO_MIMES
        max_bytes = MAX_STATUS_IMAGE_BYTES if status_type == StatusType.IMAGE else MAX_STATUS_VIDEO_BYTES
        try:
            _, safe_ext = validate_uploaded_file(media_file, allowed_mimes=allowed, max_bytes=max_bytes)
        except ValidationError as exc:
            msg = exc.messages[0] if exc.messages else "Média invalide."
            raise DomainError(msg, code="invalid_status_media") from exc
        storage_path = default_storage.save(build_uuid_storage_path("statuses", safe_ext), media_file)
        media_url = default_storage.url(storage_path)

    status_obj = Status.objects.create(
        user=user,
        type=status_type,
        content=cleaned_content or None,
        media_url=media_url,
        media_storage_path=storage_path,
        background_color=(background_color or "").strip()[:20] or None,
        duration_seconds=duration_seconds,
        privacy_mode=privacy_mode,
        expires_at=timezone.now() + timedelta(hours=STATUS_TTL_HOURS),
    )
    if privacy_mode == StatusPrivacyMode.ONLY_SHARE_WITH and allowed_user_ids:
        status_obj.allowed_users.set(User.objects.filter(pk__in=allowed_user_ids))
    elif privacy_mode == StatusPrivacyMode.CONTACTS_EXCEPT and excluded_user_ids:
        status_obj.excluded_users.set(User.objects.filter(pk__in=excluded_user_ids))
    return status_obj


@transaction.atomic
def delete_status(user: User, status_id) -> bool:
    """Suppression manuelle d'un statut actif par son auteur avant les 24h."""
    st = Status.objects.filter(pk=status_id).first()
    if st is None:
        raise DomainError("Statut introuvable.")
    if st.user_id != user.pk:
        raise PermissionDeniedError("Seul l'auteur peut supprimer ce statut.")
    if st.media_storage_path:
        try:
            default_storage.delete(st.media_storage_path)
        except Exception:
            logger.warning("Impossible de supprimer le fichier média du statut %s", st.id)
    st.delete()
    return True


@transaction.atomic
def reply_to_status(viewer: User, status_id, content: str):
    """Répond ou réagit directement à un statut en envoyant un message privé à son auteur."""
    from chat.services.conversation import get_or_create_direct_conversation
    from chat.services.message import send_message

    st = Status.objects.select_related("user").filter(pk=status_id).first()
    if st is None or not can_view_status(viewer, st):
        raise PermissionDeniedError("Vous ne pouvez pas répondre à ce statut.")
    if st.user_id == viewer.pk:
        raise DomainError("Vous ne pouvez pas répondre à votre propre statut.")
    cleaned = (content or "").strip()
    if not cleaned:
        raise DomainError("Votre réponse ne peut pas être vide.")

    conv = get_or_create_direct_conversation(viewer, st.user)
    snippet = (st.content or f"Statut {st.get_type_display()}")[:60]
    return send_message(conv, viewer, content=f"↩️ Statut « {snippet} » : {cleaned}")


@transaction.atomic
def record_status_view(status_obj: Status, viewer: User) -> StatusView | None:
    """Enregistre la vue d'un statut par un contact autorisé (idempotent)."""
    if not can_view_status(viewer, status_obj):
        raise PermissionDeniedError("Vous n'avez pas accès à ce statut.")
    if status_obj.user_id == viewer.pk:
        return None
    view, _ = StatusView.objects.get_or_create(status=status_obj, viewer=viewer)
    return view


def list_status_viewers(status_obj: Status, requester: User) -> QuerySet[StatusView]:
    """Retourne les viewers d'un statut (strictement réservé à l'auteur, PRD §2.3)."""
    if status_obj.user_id != requester.pk:
        raise PermissionDeniedError("Seul l'auteur du statut peut consulter la liste des vues.")
    return StatusView.objects.filter(status=status_obj, viewer__isnull=False).select_related("viewer").order_by("-viewed_at")


@transaction.atomic
def hide_statuses_from_contact(user: User, contact: User) -> StatusExclusion:
    """Masque les statuts d'un contact (STA-05)."""
    if user.pk == contact.pk:
        raise DomainError("Action impossible sur votre propre compte.")
    exclusion, _ = StatusExclusion.objects.get_or_create(user=user, excluded_user=contact)
    return exclusion


@transaction.atomic
def unhide_statuses_from_contact(user: User, contact: User) -> bool:
    deleted, _ = StatusExclusion.objects.filter(user=user, excluded_user=contact).delete()
    return bool(deleted)


@transaction.atomic
def delete_expired_statuses() -> int:
    """Supprime les statuts expirés (> 24h) ainsi que leurs fichiers associés du stockage."""
    expired = list(Status.objects.filter(expires_at__lte=timezone.now()))
    count = len(expired)
    for st in expired:
        if st.media_storage_path:
            try:
                default_storage.delete(st.media_storage_path)
            except Exception:
                logger.warning("Impossible de supprimer le fichier média du statut %s", st.id)
    if count:
        Status.objects.filter(pk__in=[s.pk for s in expired]).delete()
    return count


@transaction.atomic
def anonymize_old_status_views(days: int = 7) -> int:
    """Anonymise les vues de statuts âgées de plus de `days` jours (PRD §2.3)."""
    cutoff = timezone.now() - timedelta(days=days)
    return StatusView.objects.filter(viewer__isnull=False, viewed_at__lte=cutoff).update(viewer=None)


__all__ = [
    "anonymize_old_status_views",
    "can_view_status",
    "create_status",
    "delete_expired_statuses",
    "delete_status",
    "hide_statuses_from_contact",
    "list_status_viewers",
    "list_visible_statuses",
    "record_status_view",
    "reply_to_status",
    "unhide_statuses_from_contact",
]
