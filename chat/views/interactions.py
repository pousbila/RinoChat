"""Vues API et HTML V2.1/V2.2 : interactions messages, sondages, galerie, recherche avancée et appels WebRTC."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect, render
from django.utils.dateparse import parse_datetime
from django.views import View
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from chat.models import Conversation, Poll
from chat.services.calls import end_call, join_call, list_user_calls, start_call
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
    serialize_poll,
    set_conversation_wallpaper,
    set_disappearing_timer,
    toggle_conversation_lock,
    toggle_reaction,
    toggle_star_message,
    vote_poll,
)
from chat.services.message import serialize_message_payload
from core.enums import CallStatus, CallType
from core.exceptions import DomainError, PermissionDeniedError


class MessageReactionAPIView(APIView):
    """POST /api/chat/messages/<id>/react/ — ajoute ou retire une réaction emoji."""

    permission_classes = [IsAuthenticated]

    def post(self, request, message_id):
        res = toggle_reaction(request.user, message_id, request.data.get("emoji", ""))
        return Response(res)


class MessageEditDeleteAPIView(APIView):
    """PATCH/DELETE /api/chat/messages/<id>/ — éditer (15 min) ou supprimer (pour moi / pour tous)."""

    permission_classes = [IsAuthenticated]

    def patch(self, request, message_id):
        msg = edit_message(request.user, message_id, request.data.get("content", ""))
        return Response(serialize_message_payload(msg))

    def delete(self, request, message_id):
        scope = request.query_params.get("scope") or request.data.get("scope") or "me"
        if scope == "everyone":
            msg = delete_message_for_everyone(request.user, message_id)
            return Response(serialize_message_payload(msg))
        delete_message_for_me(request.user, message_id)
        return Response({"status": "hidden"})


class MessageForwardAPIView(APIView):
    """POST /api/chat/messages/<id>/forward/ — transfère un message vers une conversation."""

    permission_classes = [IsAuthenticated]

    def post(self, request, message_id):
        target_id = request.data.get("target_conversation_id")
        if not target_id:
            return Response({"error": {"code": "missing_target", "message": "target_conversation_id requis."}}, status=400)
        msg = forward_message(request.user, message_id, target_id)
        return Response(serialize_message_payload(msg), status=status.HTTP_201_CREATED)


class MessageStarAPIView(APIView):
    """POST /api/chat/messages/<id>/star/ — ajoute ou retire des favoris."""

    permission_classes = [IsAuthenticated]

    def post(self, request, message_id):
        starred = toggle_star_message(request.user, message_id)
        return Response({"starred": starred})


class StarredMessagesListAPIView(APIView):
    """GET /api/chat/starred/ — liste les messages étoilés de l'utilisateur."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        stars = list_starred_messages(request.user)
        return Response(
            {
                "results": [
                    {
                        "id": str(s.id),
                        "starred_at": s.created_at.isoformat(),
                        "message": serialize_message_payload(s.message),
                    }
                    for s in stars
                ]
            }
        )


class MessageReminderAPIView(APIView):
    """POST /api/chat/messages/<id>/remind/ — programme un rappel sur un message."""

    permission_classes = [IsAuthenticated]

    def post(self, request, message_id):
        raw_dt = request.data.get("remind_at")
        dt = parse_datetime(raw_dt) if raw_dt else None
        if dt is None:
            return Response({"error": {"code": "invalid_datetime", "message": "Date ISO 8601 requise."}}, status=400)
        rem = create_message_reminder(request.user, message_id, dt, request.data.get("note", ""))
        return Response({"id": str(rem.id), "remind_at": rem.remind_at.isoformat()}, status=status.HTTP_201_CREATED)


class ViewOnceOpenAPIView(APIView):
    """POST /api/chat/messages/<id>/view-once/ — consulte un média vue unique une seule fois."""

    permission_classes = [IsAuthenticated]

    def post(self, request, message_id):
        return Response(open_view_once_media(request.user, message_id))


class ConversationSettingsV2APIView(APIView):
    """PATCH /api/chat/conversations/<id>/v2-settings/ — messages éphémères, fond d'écran, verrouillage."""

    permission_classes = [IsAuthenticated]

    def patch(self, request, conversation_id):
        data = {}
        if "disappearing_seconds" in request.data:
            conv = set_disappearing_timer(request.user, conversation_id, int(request.data["disappearing_seconds"]))
            data["disappearing_seconds"] = conv.disappearing_seconds
        if "wallpaper" in request.data:
            conv = set_conversation_wallpaper(request.user, conversation_id, request.data["wallpaper"])
            data["wallpaper"] = conv.wallpaper
        if request.data.get("toggle_lock"):
            data["is_locked"] = toggle_conversation_lock(request.user, conversation_id)
        return Response(data)


class ConversationPollsAPIView(APIView):
    """GET/POST /api/chat/conversations/<id>/polls/ — liste et création de sondages."""

    permission_classes = [IsAuthenticated]

    def get(self, request, conversation_id):
        polls = Poll.objects.filter(conversation_id=conversation_id).prefetch_related("options")
        return Response({"results": [serialize_poll(p, request.user) for p in polls]})

    def post(self, request, conversation_id):
        poll = create_poll(
            request.user,
            conversation_id,
            question=request.data.get("question", ""),
            options=request.data.get("options") or [],
            allows_multiple=bool(request.data.get("allows_multiple", False)),
            is_anonymous=bool(request.data.get("is_anonymous", False)),
        )
        return Response(serialize_poll(poll, request.user), status=status.HTTP_201_CREATED)


class PollVoteAPIView(APIView):
    """POST /api/chat/polls/<poll_id>/vote/ — voter pour une option."""

    permission_classes = [IsAuthenticated]

    def post(self, request, poll_id):
        option_id = request.data.get("option_id")
        if not option_id:
            return Response({"error": {"code": "missing_option", "message": "option_id requis."}}, status=400)
        return Response(vote_poll(request.user, poll_id, option_id))


class ConversationGalleryAPIView(APIView):
    """GET /api/chat/conversations/<id>/gallery/ — médias, vocaux, documents et liens partagés."""

    permission_classes = [IsAuthenticated]

    def get(self, request, conversation_id):
        gal = get_conversation_media_gallery(request.user, conversation_id)
        return Response({k: [serialize_message_payload(m) for m in v] for k, v in gal.items()})


class AdvancedSearchAPIView(APIView):
    """GET /api/chat/search/advanced/ — filtres par expéditeur, dates et type (images/documents/voice/links)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        date_from = parse_datetime(request.query_params.get("date_from", "") or "")
        date_to = parse_datetime(request.query_params.get("date_to", "") or "")
        msgs = search_messages_advanced(
            request.user,
            query=request.query_params.get("q", ""),
            conversation_id=request.query_params.get("conversation_id") or None,
            sender_id=request.query_params.get("sender_id") or None,
            media_type=request.query_params.get("type") or None,
            date_from=date_from,
            date_to=date_to,
        )
        return Response({"results": [serialize_message_payload(m) for m in msgs]})


class CallListCreateAPIView(APIView):
    """GET/POST /api/chat/calls/ — historique et lancement d'appels WebRTC / Huddles."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        calls = list_user_calls(request.user)
        return Response(
            {
                "results": [
                    {
                        "id": str(c.id),
                        "conversation_id": str(c.conversation_id),
                        "call_type": c.call_type,
                        "status": c.status,
                        "initiator_name": c.initiator.display_name,
                        "participants_count": c.participants.count(),
                        "started_at": c.started_at.isoformat(),
                        "ended_at": c.ended_at.isoformat() if c.ended_at else None,
                    }
                    for c in calls
                ]
            }
        )

    def post(self, request):
        conv_id = request.data.get("conversation_id")
        if not conv_id:
            return Response({"error": {"code": "missing_conversation", "message": "conversation_id requis."}}, status=400)
        session = start_call(request.user, conv_id, call_type=request.data.get("call_type", CallType.AUDIO))
        return Response(
            {
                "id": str(session.id),
                "conversation_id": str(session.conversation_id),
                "call_type": session.call_type,
                "status": session.status,
                "ws_url": f"/ws/call/{session.conversation_id}/",
            },
            status=status.HTTP_201_CREATED,
        )


class CallActionAPIView(APIView):
    """POST /api/chat/calls/<call_id>/<action>/ — rejoindre ou terminer un appel."""

    permission_classes = [IsAuthenticated]

    def post(self, request, call_id):
        action = request.data.get("action", "end")
        if action == "join":
            session = join_call(request.user, call_id)
        else:
            session = end_call(request.user, call_id, status=request.data.get("status", CallStatus.ENDED))
        return Response({"id": str(session.id), "status": session.status})


class CallsPageView(LoginRequiredMixin, View):
    """Page HTML /calls/ — onglet Appels activé (historique + lancement appel audio/vidéo/Huddle WebRTC)."""

    template_name = "chat/calls.html"

    def get(self, request):
        active_call_conv = request.GET.get("c", "")
        active_call_type = request.GET.get("type", CallType.AUDIO)
        conversations = list(Conversation.objects.for_user(request.user).exclude(type="saved")[:30])
        return render(
            request,
            self.template_name,
            {
                "calls": list_user_calls(request.user),
                "conversations": conversations,
                "active_call_conv": active_call_conv,
                "active_call_type": active_call_type,
                "stun_url": getattr(settings, "WEBRTC_STUN_URL", "stun:stun.l.google.com:19302"),
            },
        )

    def post(self, request):
        action = request.POST.get("action")
        try:
            if action == "start_call":
                conv_id = request.POST.get("conversation_id")
                call_type = request.POST.get("call_type", CallType.AUDIO)
                session = start_call(request.user, conv_id, call_type=call_type)
                messages.success(request, "Appel initialisé. Connexion WebRTC prête.")
                return redirect(f"/calls/?c={session.conversation_id}&type={session.call_type}")
            if action == "end_call":
                end_call(request.user, request.POST.get("call_id"))
                messages.info(request, "Appel terminé.")
        except (DomainError, PermissionDeniedError) as exc:
            messages.error(request, exc.message)
        return redirect("calls-page")
