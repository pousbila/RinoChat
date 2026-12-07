"""Vues API et HTML des paramètres utilisateur et suppression de compte."""

from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.views import View
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.serializers.settings import AccountDeletionSerializer, UserSettingsSerializer
from accounts.services.account_deletion import request_account_deletion
from accounts.services.profile import get_user_settings, update_settings
from core.enums import (
    AutoDownloadMode,
    FontFamily,
    GroupInvitePrivacy,
    LanguageChoice,
    NotifyCommunityMode,
    NotifyMode,
    PrivacyLevel,
    StatusVisibility,
    ThemeMode,
)


class SettingsAPIView(APIView):
    """GET / PATCH des préférences utilisateur."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        settings_obj = get_user_settings(request.user)
        return Response(UserSettingsSerializer(settings_obj).data)

    def patch(self, request):
        settings_obj = get_user_settings(request.user)
        serializer = UserSettingsSerializer(settings_obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            updated = update_settings(request.user, **serializer.validated_data)
        except ValidationError as exc:
            errors = exc.message_dict if hasattr(exc, "message_dict") else {"non_field_errors": exc.messages}
            return Response({"errors": errors}, status=status.HTTP_400_BAD_REQUEST)
        return Response(UserSettingsSerializer(updated).data)


class AccountDeletionAPIView(APIView):
    """POST pour planifier la suppression de compte (confirmation mot de passe)."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = AccountDeletionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            request_account_deletion(request.user, serializer.validated_data["password"])
        except ValidationError as exc:
            errors = exc.message_dict if hasattr(exc, "message_dict") else {"non_field_errors": exc.messages}
            return Response({"errors": errors}, status=status.HTTP_400_BAD_REQUEST)
        logout(request)
        return Response(
            {"message": "Suppression de compte planifiée. Vos données seront effacées sous 30 jours."},
            status=status.HTTP_200_OK,
        )


class SettingsPageView(LoginRequiredMixin, View):
    """Page HTML des paramètres (thème, police, notifications, confidentialité)."""

    def _context(self, request, extra=None):
        ctx = {
            "user_settings": get_user_settings(request.user),
            "themes": ThemeMode.choices,
            "languages": LanguageChoice.choices,
            "fonts": FontFamily.choices,
            "notify_modes": NotifyMode.choices,
            "notify_community_modes": NotifyCommunityMode.choices,
            "privacy_levels": PrivacyLevel.choices,
            "group_invite_choices": GroupInvitePrivacy.choices,
            "status_visibility_choices": StatusVisibility.choices,
            "auto_download_choices": AutoDownloadMode.choices,
            "disappearing_choices": [
                (0, "Désactivé"),
                (86400, "24 heures"),
                (604800, "7 jours"),
                (7776000, "90 jours"),
            ],
            "wallpaper_choices": [
                ("default", "Neutre RinoChat"),
                ("ocean", "Brume Cyan"),
                ("dots", "Points subtils"),
                ("minimal", "Épuré"),
            ],
        }
        if extra:
            ctx.update(extra)
        return ctx

    def get(self, request):
        return render(request, "accounts/settings.html", self._context(request))

    def post(self, request):
        payload = {
            "theme": request.POST.get("theme"),
            "language": request.POST.get("language"),
            "font_family": request.POST.get("font_family"),
            "read_receipts_enabled": request.POST.get("read_receipts_enabled") == "on",
            "enter_to_send": request.POST.get("enter_to_send") == "on",
            "notify_direct": request.POST.get("notify_direct"),
            "notify_group": request.POST.get("notify_group"),
            "notify_community": request.POST.get("notify_community"),
            "notify_status_updates": request.POST.get("notify_status_updates") == "on",
            "notify_sound": request.POST.get("notify_sound") == "on",
            "notify_web_push": request.POST.get("notify_web_push") == "on",
            "privacy_last_seen": request.POST.get("privacy_last_seen"),
            "privacy_online": request.POST.get("privacy_online"),
            "privacy_avatar": request.POST.get("privacy_avatar"),
            "privacy_group_invite": request.POST.get("privacy_group_invite"),
            "privacy_status_visibility": request.POST.get("privacy_status_visibility"),
            "privacy_calls": request.POST.get("privacy_calls"),
            "privacy_forward_link": request.POST.get("privacy_forward_link"),
            "default_disappearing_seconds": int(request.POST.get("default_disappearing_seconds") or 0)
            if "default_disappearing_seconds" in request.POST
            else None,
            "notify_message_preview": request.POST.get("notify_message_preview") == "on"
            if "notify_message_preview_present" in request.POST
            else None,
            "chat_wallpaper": request.POST.get("chat_wallpaper"),
            "auto_download_media": request.POST.get("auto_download_media"),
            "dnd_start": request.POST.get("dnd_start") or None if "dnd_start" in request.POST else None,
            "dnd_end": request.POST.get("dnd_end") or None if "dnd_end" in request.POST else None,
        }
        filtered = {k: v for k, v in payload.items() if v is not None}
        try:
            update_settings(request.user, **filtered)
        except ValidationError as exc:
            errors = exc.message_dict if hasattr(exc, "message_dict") else {"non_field_errors": exc.messages}
            return render(request, "accounts/settings.html", self._context(request, {"errors": errors}))
        messages.success(request, "Paramètres enregistrés.")
        return redirect("accounts:settings")


class AccountDeletionPageView(LoginRequiredMixin, View):
    """Action HTML de demande de suppression de compte."""

    def post(self, request):
        password = request.POST.get("password", "")
        try:
            request_account_deletion(request.user, password)
        except ValidationError as exc:
            messages.error(request, exc.messages[0] if exc.messages else "Mot de passe incorrect.")
            return redirect("accounts:settings")
        logout(request)
        messages.success(request, "Suppression de compte planifiée (effacement sous 30 jours).")
        return redirect("accounts:login")
