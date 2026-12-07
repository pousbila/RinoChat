"""Vues API pour les conversations directes, la sourdine et la recherche."""

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from chat.serializers.conversation import (
    ConversationDetailSerializer,
    ConversationListSerializer,
    DirectConversationCreateSerializer,
    MuteConversationSerializer,
)
from chat.serializers.message import MessageSerializer
from chat.services.conversation import (
    get_or_create_direct_conversation,
    get_or_create_saved_messages,
    get_user_conversation,
    list_user_conversations,
    mute_conversation,
    save_draft,
    set_conversation_folder,
    toggle_archive_conversation,
    toggle_mark_unread,
    toggle_pin_conversation,
)
from chat.services.search import search_messages


class ConversationListCreateAPIView(APIView):
    """GET liste des conversations actives / POST démarrer une conversation 1-to-1."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        conv_type = request.query_params.get("type")
        qs = list_user_conversations(request.user, conv_type=conv_type)
        serializer = ConversationListSerializer(qs, many=True, context={"request": request})
        return Response(serializer.data)

    def post(self, request):
        serializer = DirectConversationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        recipient_id = serializer.validated_data.get("recipient_id")
        recipient_email = serializer.validated_data.get("recipient_email")
        if recipient_id:
            recipient = get_object_or_404(User, pk=recipient_id, is_active=True)
        else:
            recipient = get_object_or_404(User, email__iexact=recipient_email.strip(), is_active=True)
        conversation = get_or_create_direct_conversation(request.user, recipient)
        out = ConversationDetailSerializer(conversation, context={"request": request})
        return Response(out.data, status=status.HTTP_201_CREATED)


class ConversationDetailAPIView(APIView):
    """GET détail d'une conversation autorisée."""

    permission_classes = [IsAuthenticated]

    def get(self, request, conversation_id):
        conversation = get_user_conversation(request.user, conversation_id)
        return Response(ConversationDetailSerializer(conversation, context={"request": request}).data)


class ConversationMuteAPIView(APIView):
    """POST met en sourdine ou réactive les notifications d'une conversation."""

    permission_classes = [IsAuthenticated]

    def post(self, request, conversation_id):
        conversation = get_user_conversation(request.user, conversation_id)
        serializer = MuteConversationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        participant = mute_conversation(request.user, conversation, serializer.validated_data["duration"])
        return Response({"muted_until": participant.muted_until})


class MessageSearchAPIView(APIView):
    """GET recherche full-text dans les messages de l'utilisateur connecté."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        query = request.query_params.get("q", "")
        results = search_messages(request.user, query)[:50]
        return Response({"query": query, "results": MessageSerializer(results, many=True).data})


class ConversationDraftAPIView(APIView):
    """PATCH sauvegarde le brouillon synchronisé d'une conversation."""

    permission_classes = [IsAuthenticated]

    def patch(self, request, conversation_id):
        conversation = get_user_conversation(request.user, conversation_id)
        participant = save_draft(request.user, conversation, str(request.data.get("draft_text", "")))
        return Response({"draft_text": participant.draft_text})


class ConversationOrganizationAPIView(APIView):
    """POST actions d'organisation sur une conversation (pin, archive, unread, folder)."""

    permission_classes = [IsAuthenticated]

    def post(self, request, conversation_id):
        conversation = get_user_conversation(request.user, conversation_id)
        action = request.data.get("action")
        if action == "pin":
            p = toggle_pin_conversation(request.user, conversation)
            return Response({"is_pinned": p.is_pinned})
        if action == "archive":
            p = toggle_archive_conversation(request.user, conversation)
            return Response({"is_archived": p.is_archived})
        if action == "unread":
            p = toggle_mark_unread(request.user, conversation)
            return Response({"marked_unread": p.marked_unread})
        if action == "folder":
            p = set_conversation_folder(request.user, conversation, str(request.data.get("folder", "")))
            return Response({"folder": p.folder})
        return Response({"error": "Action inconnue."}, status=status.HTTP_400_BAD_REQUEST)


class SavedMessagesAPIView(APIView):
    """GET retourne ou crée l'espace Messages enregistrés."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        conv = get_or_create_saved_messages(request.user)
        return Response(ConversationDetailSerializer(conv, context={"request": request}).data)
