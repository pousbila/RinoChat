"""Services métier de profil (@handle, disponibilité, avatar) et paramètres utilisateur."""

import re
from typing import Any

from django.core.exceptions import ValidationError
from django.core.files.storage import default_storage
from django.db import transaction

from accounts.models import User, UserSettings
from core.enums import AvailabilityStatus
from core.validators import AVATAR_MIMES, MAX_AVATAR_BYTES, build_uuid_storage_path, validate_uploaded_file

HANDLE_RE = re.compile(r"^[a-z0-9_]{3,30}$")

ALLOWED_SETTINGS_FIELDS = {
    "theme",
    "language",
    "read_receipts_enabled",
    "enter_to_send",
    "notify_direct",
    "notify_group",
    "notify_community",
    "notify_status_updates",
    "notify_sound",
    "notify_web_push",
    "privacy_last_seen",
    "privacy_online",
    "privacy_avatar",
    "privacy_group_invite",
    "privacy_status_visibility",
    "privacy_calls",
    "privacy_forward_link",
    "default_disappearing_seconds",
    "dnd_start",
    "dnd_end",
    "notify_message_preview",
    "chat_wallpaper",
    "auto_download_media",
    "font_family",
}


def get_user_settings(user: User) -> UserSettings:
    """Retourne (ou initialise) les préférences d'un utilisateur."""
    settings_obj, _ = UserSettings.objects.get_or_create(user=user)
    return settings_obj


@transaction.atomic
def update_profile(
    user: User,
    *,
    display_name: str | None = None,
    bio: str | None = None,
    handle: str | None = None,
    availability_status: str | None = None,
    status_message: str | None = None,
    avatar_file: Any = None,
    avatar_url: str | None = None,
) -> User:
    """Met à jour le profil utilisateur (nom, @handle, bio, disponibilité, photo JPEG/PNG ≤ 5 Mo)."""
    update_fields: list[str] = []

    if display_name is not None:
        cleaned_name = display_name.strip()
        if len(cleaned_name) < 2 or len(cleaned_name) > 50:
            raise ValidationError({"display_name": "Le nom d'affichage doit contenir entre 2 et 50 caractères."})
        user.display_name = cleaned_name
        update_fields.append("display_name")

    if bio is not None:
        cleaned_bio = bio.strip()
        if len(cleaned_bio) > 139:
            raise ValidationError({"bio": "La bio ne peut pas dépasser 139 caractères."})
        user.bio = cleaned_bio
        update_fields.append("bio")

    if handle is not None:
        cleaned_handle = handle.strip().lstrip("@").lower()
        if cleaned_handle == "":
            user.handle = None
        else:
            if not HANDLE_RE.match(cleaned_handle):
                raise ValidationError(
                    {"handle": "Le @pseudo doit contenir entre 3 et 30 caractères (lettres, chiffres ou _)."}
                )
            if User.objects.filter(handle__iexact=cleaned_handle).exclude(pk=user.pk).exists():
                raise ValidationError({"handle": "Ce @pseudo est déjà pris."})
            user.handle = cleaned_handle
        update_fields.append("handle")

    if availability_status is not None:
        if availability_status not in AvailabilityStatus.values:
            raise ValidationError({"availability_status": "Statut de disponibilité invalide."})
        user.availability_status = availability_status
        update_fields.append("availability_status")

    if status_message is not None:
        cleaned_msg = status_message.strip()
        if len(cleaned_msg) > 80:
            raise ValidationError({"status_message": "Le statut personnalisé ne peut pas dépasser 80 caractères."})
        user.status_message = cleaned_msg or None
        update_fields.append("status_message")

    if avatar_file is not None:
        _, safe_ext = validate_uploaded_file(
            avatar_file,
            allowed_mimes=AVATAR_MIMES,
            max_bytes=MAX_AVATAR_BYTES,
        )
        storage_path = build_uuid_storage_path("avatars", safe_ext)
        saved_path = default_storage.save(storage_path, avatar_file)
        user.avatar_url = default_storage.url(saved_path)
        update_fields.append("avatar_url")
    elif avatar_url is not None:
        user.avatar_url = avatar_url.strip() or None
        update_fields.append("avatar_url")

    if update_fields:
        user.save(update_fields=update_fields)
    return user


@transaction.atomic
def update_settings(user: User, **data: Any) -> UserSettings:
    """Met à jour les préférences de notifications, confidentialité, thème, langue et police."""
    settings_obj = get_user_settings(user)
    update_fields: list[str] = []

    for field, value in data.items():
        if field not in ALLOWED_SETTINGS_FIELDS:
            continue
        model_field = UserSettings._meta.get_field(field)
        if model_field.choices:
            valid_values = {choice[0] for choice in model_field.choices}
            if value not in valid_values:
                raise ValidationError({field: f"Valeur invalide pour {field}."})
        setattr(settings_obj, field, value)
        update_fields.append(field)

    if update_fields:
        update_fields.append("updated_at")
        settings_obj.save(update_fields=update_fields)
    user.settings = settings_obj
    return settings_obj
