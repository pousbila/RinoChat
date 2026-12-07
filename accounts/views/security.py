"""Vues de sécurité V2.3 : 2FA TOTP, Chat Lock PIN, appareils actifs, export RGPD, Bots & JWT logout."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponse
from django.shortcuts import render
from django.views import View
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import BotWebhook
from accounts.services.profile import get_user_settings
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
)
from chat.models import Conversation
from chat.services.message import send_message, serialize_message_payload
from core.exceptions import DomainError, PermissionDeniedError


class SecurityPageView(LoginRequiredMixin, View):
    """Page HTML /accounts/security/ — 2FA TOTP, Chat Lock PIN, appareils, export RGPD et Bots."""

    template_name = "accounts/security.html"

    def _ctx(self, request, **extra):
        if request.session.session_key:
            register_device_session(
                request.user,
                request.session.session_key,
                request.META.get("HTTP_USER_AGENT", ""),
                request.META.get("REMOTE_ADDR"),
            )
        ctx = {
            "user_settings": get_user_settings(request.user),
            "sessions": list_active_sessions(request.user),
            "current_session_key": request.session.session_key,
            "bots": BotWebhook.objects.filter(owner=request.user).select_related("bot_user"),
        }
        ctx.update(extra)
        return ctx

    def get(self, request):
        return render(request, self.template_name, self._ctx(request))

    def post(self, request):
        action = request.POST.get("action")
        extra = {}
        try:
            if action == "setup_2fa":
                extra["totp_setup"] = setup_totp(request.user)
                messages.info(request, "Scannez le QR Code puis saisissez le code à 6 chiffres pour activer la 2FA.")
            elif action == "enable_2fa":
                backup_codes = enable_totp(request.user, request.POST.get("code", ""))
                extra["backup_codes"] = backup_codes
                messages.success(request, "Double authentification (2FA) activée ! Conservez vos codes de secours.")
            elif action == "disable_2fa":
                disable_totp(request.user)
                messages.info(request, "Double authentification (2FA) désactivée.")
            elif action == "set_chat_lock":
                set_chat_lock_pin(request.user, request.POST.get("pin", ""))
                messages.success(request, "Code PIN de verrouillage de conversations enregistré.")
            elif action == "disable_chat_lock":
                disable_chat_lock(request.user)
                messages.info(request, "Verrouillage de conversations désactivé.")
            elif action == "revoke_session":
                revoke_device_session(request.user, request.POST.get("session_id"))
                messages.success(request, "Appareil déconnecté à distance.")
            elif action == "create_bot":
                _, raw_token = create_bot_webhook(
                    request.user,
                    request.POST.get("bot_name", ""),
                    request.POST.get("webhook_url", ""),
                )
                extra["new_bot_token"] = raw_token
                messages.success(request, "Bot créé ! Copiez le jeton maintenant (il ne sera plus affiché).")
        except (ValidationError, PermissionDenied) as exc:
            msg = exc.messages[0] if hasattr(exc, "messages") and exc.messages else str(exc)
            messages.error(request, msg)
        return render(request, self.template_name, self._ctx(request, **extra))


class GdprExportDownloadView(LoginRequiredMixin, View):
    """GET /accounts/security/gdpr-export/ — téléchargement direct de l'archive ZIP RGPD."""

    def get(self, request):
        zip_bytes = build_gdpr_export_zip(request.user)
        response = HttpResponse(zip_bytes, content_type="application/zip")
        response["Content-Disposition"] = 'attachment; filename="rinochat-gdpr-export.zip"'
        return response


class TwoFactorAPIView(APIView):
    """POST /api/v1/accounts/security/2fa/ — setup, enable, disable 2FA TOTP."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        action = request.data.get("action")
        if action == "setup":
            return Response(setup_totp(request.user))
        if action == "enable":
            codes = enable_totp(request.user, request.data.get("code", ""))
            return Response({"two_factor_enabled": True, "backup_codes": codes})
        if action == "disable":
            disable_totp(request.user)
            return Response({"two_factor_enabled": False})
        return Response({"error": {"code": "invalid_action", "message": "Action 2FA invalide."}}, status=400)


class ChatLockAPIView(APIView):
    """POST /api/v1/accounts/security/chat-lock/ — set, verify, disable Chat Lock PIN."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        action = request.data.get("action")
        if action == "set":
            set_chat_lock_pin(request.user, request.data.get("pin", ""))
            return Response({"chat_lock_enabled": True})
        if action == "verify":
            ok = verify_chat_lock_pin(request.user, request.data.get("pin", ""))
            if ok:
                unlocked = set(request.session.get("unlocked_chats") or [])
                if request.data.get("conversation_id"):
                    unlocked.add(str(request.data["conversation_id"]))
                    request.session["unlocked_chats"] = list(unlocked)
            return Response({"valid": ok}, status=200 if ok else 403)
        if action == "disable":
            disable_chat_lock(request.user)
            return Response({"chat_lock_enabled": False})
        return Response({"error": {"code": "invalid_action", "message": "Action Chat Lock invalide."}}, status=400)


class DeviceSessionsAPIView(APIView):
    """GET/DELETE /api/v1/accounts/security/sessions/ — liste et révocation d'appareils."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        items = list_active_sessions(request.user)
        return Response(
            {
                "results": [
                    {
                        "id": str(s.id),
                        "device_label": s.device_label,
                        "ip_address": s.ip_address,
                        "last_active_at": s.last_active_at.isoformat(),
                    }
                    for s in items
                ]
            }
        )

    def delete(self, request):
        sid = request.data.get("session_id") or request.query_params.get("session_id")
        if not sid:
            return Response({"error": {"code": "missing_session", "message": "session_id requis."}}, status=400)
        revoke_device_session(request.user, sid)
        return Response({"status": "revoked"})


class BotWebhookAPIView(APIView):
    """GET/POST /api/v1/bots/ — création et liste des bots d'automatisation."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        bots = BotWebhook.objects.filter(owner=request.user).select_related("bot_user")
        return Response(
            {
                "results": [
                    {
                        "id": str(b.id),
                        "name": b.bot_user.display_name,
                        "handle": b.bot_user.handle,
                        "token_prefix": b.token_prefix,
                        "webhook_url": b.webhook_url,
                        "is_active": b.is_active,
                    }
                    for b in bots
                ]
            }
        )

    def post(self, request):
        bot, raw_token = create_bot_webhook(
            request.user,
            request.data.get("name", ""),
            request.data.get("webhook_url", ""),
        )
        return Response(
            {
                "id": str(bot.id),
                "bot_user_id": str(bot.bot_user_id),
                "name": bot.bot_user.display_name,
                "token": raw_token,
            },
            status=status.HTTP_201_CREATED,
        )


class BotSendMessageAPIView(APIView):
    """POST /api/v1/bots/send/ — envoi de message authentifié par en-tête `X-Bot-Token`."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        raw_token = request.headers.get("X-Bot-Token", "")
        bot_user = authenticate_bot_token(raw_token)
        if bot_user is None:
            return Response({"error": {"code": "invalid_bot_token", "message": "Jeton bot invalide."}}, status=401)
        conv = Conversation.objects.filter(pk=request.data.get("conversation_id")).first()
        if conv is None:
            return Response({"error": {"code": "not_found", "message": "Conversation introuvable."}}, status=404)
        try:
            msg = send_message(conv, bot_user, content=request.data.get("content", ""))
        except (DomainError, PermissionDeniedError) as exc:
            return Response({"error": {"code": exc.code, "message": exc.message}}, status=exc.status_code)
        return Response(serialize_message_payload(msg), status=status.HTTP_201_CREATED)


class JWTLogoutAPIView(APIView):
    """POST /api/v1/auth/token/logout/ — révoque un refresh token JWT dans la blacklist."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh = request.data.get("refresh")
        if not refresh:
            return Response({"error": {"code": "missing_refresh", "message": "Token refresh requis."}}, status=400)
        try:
            token = RefreshToken(refresh)
            token.blacklist()
        except Exception:
            return Response({"error": {"code": "invalid_token", "message": "Refresh token invalide."}}, status=400)
        return Response({"status": "blacklisted"})
