"""Vues API pour l'historique paginé par curseur, l'envoi et les accusés de réception."""

from django.utils.decorators import method_decorator
from django_ratelimit.decorators import ratelimit
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from chat.serializers.message import MessageCreateSerializer, MessageSerializer
from chat.services.conversation import get_user_conversation
from chat.services.message import list_messages, mark_messages_delivered, mark_messages_read, send_message
from core.pagination import MessageCursorPagination


class MessageListCreateAPIView(APIView):
    """GET messages (curseur 50/page + resync after_id) / POST envoyer texte ou fichier."""

    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get(self, request, conversation_id):
        conversation = get_user_conversation(request.user, conversation_id)
        after_id = request.query_params.get("after_id")
        qs = list_messages(conversation, request.user, after_id=after_id)
        if after_id:
            return Response({"results": MessageSerializer(qs.order_by("created_at"), many=True).data})
        paginator = MessageCursorPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        serializer = MessageSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    @method_decorator(ratelimit(key="user", rate="60/m", method="POST", block=True))
    def post(self, request, conversation_id):
        from django.utils.dateparse import parse_datetime

        conversation = get_user_conversation(request.user, conversation_id)
        serializer = MessageCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        raw_sched = request.data.get("scheduled_for")
        sched_dt = parse_datetime(raw_sched) if raw_sched else None
        raw_lat = request.data.get("location_lat")
        raw_lng = request.data.get("location_lng")
        raw_dur = request.data.get("voice_duration_seconds")
        message = send_message(
            conversation,
            request.user,
            content=serializer.validated_data.get("content"),
            attachment=serializer.validated_data.get("attachment"),
            reply_to_id=request.data.get("reply_to_id") or None,
            is_voice=str(request.data.get("is_voice", "")).lower() in ("1", "true", "yes"),
            voice_duration_seconds=int(raw_dur) if raw_dur else None,
            is_view_once=str(request.data.get("is_view_once", "")).lower() in ("1", "true", "yes"),
            is_silent=str(request.data.get("is_silent", "")).lower() in ("1", "true", "yes"),
            scheduled_for=sched_dt,
            location_lat=float(raw_lat) if raw_lat not in (None, "") else None,
            location_lng=float(raw_lng) if raw_lng not in (None, "") else None,
            location_label=request.data.get("location_label", ""),
        )
        return Response(MessageSerializer(message).data, status=status.HTTP_201_CREATED)


class MarkReadAPIView(APIView):
    """POST marque les messages de la conversation comme lus."""

    permission_classes = [IsAuthenticated]

    def post(self, request, conversation_id):
        conversation = get_user_conversation(request.user, conversation_id)
        read_ids = mark_messages_read(conversation, request.user)
        return Response({"read_message_ids": read_ids})


class MarkDeliveredAPIView(APIView):
    """POST marque les messages de la conversation comme livrés."""

    permission_classes = [IsAuthenticated]

    def post(self, request, conversation_id):
        conversation = get_user_conversation(request.user, conversation_id)
        delivered_ids = mark_messages_delivered(conversation, request.user)
        return Response({"delivered_message_ids": delivered_ids})
