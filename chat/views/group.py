"""Vues API et HTML pour les groupes privés (création, membres, rôles, épinglage, invitation)."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from chat.models import Message
from chat.serializers.conversation import ConversationDetailSerializer, ConversationListSerializer
from chat.serializers.group import (
    GroupCreateSerializer,
    GroupMemberActionSerializer,
    GroupRoleUpdateSerializer,
    PinMessageSerializer,
)
from chat.serializers.participant import ParticipantSerializer
from chat.services.conversation import get_user_conversation, list_user_conversations
from chat.services.group import (
    add_group_member,
    create_group,
    generate_group_invite_token,
    join_group_by_token,
    pin_message,
    remove_group_member,
    update_member_role,
)
from core.enums import ConversationType
from core.exceptions import DomainError


class GroupListCreateAPIView(APIView):
    """GET mes groupes / POST créer un groupe privé."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = list_user_conversations(request.user, conv_type=ConversationType.GROUP)
        return Response(ConversationListSerializer(qs, many=True, context={"request": request}).data)

    def post(self, request):
        serializer = GroupCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        group = create_group(
            request.user,
            name=serializer.validated_data["name"],
            member_ids=serializer.validated_data.get("member_ids"),
        )
        return Response(ConversationDetailSerializer(group, context={"request": request}).data, status=status.HTTP_201_CREATED)


class GroupMemberAddAPIView(APIView):
    """POST ajouter un membre dans un groupe."""

    permission_classes = [IsAuthenticated]

    def post(self, request, conversation_id):
        conversation = get_user_conversation(request.user, conversation_id)
        serializer = GroupMemberActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target = get_object_or_404(User, pk=serializer.validated_data["user_id"], is_active=True)
        participant = add_group_member(conversation, request.user, target)
        return Response(ParticipantSerializer(participant).data, status=status.HTTP_201_CREATED)


class GroupMemberDetailAPIView(APIView):
    """PATCH changer rôle / DELETE retirer un membre ou quitter le groupe."""

    permission_classes = [IsAuthenticated]

    def patch(self, request, conversation_id, user_id):
        conversation = get_user_conversation(request.user, conversation_id)
        serializer = GroupRoleUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target = get_object_or_404(User, pk=user_id)
        participant = update_member_role(conversation, request.user, target, serializer.validated_data["role"])
        return Response(ParticipantSerializer(participant).data)

    def delete(self, request, conversation_id, user_id):
        conversation = get_user_conversation(request.user, conversation_id)
        target = get_object_or_404(User, pk=user_id)
        remove_group_member(conversation, request.user, target)
        return Response(status=status.HTTP_204_NO_CONTENT)


class PinMessageAPIView(APIView):
    """POST épingler ou désépingler un message dans un groupe/communauté."""

    permission_classes = [IsAuthenticated]

    def post(self, request, conversation_id):
        conversation = get_user_conversation(request.user, conversation_id)
        serializer = PinMessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        msg_id = serializer.validated_data.get("message_id")
        message = get_object_or_404(Message, pk=msg_id) if msg_id else None
        updated = pin_message(conversation, request.user, message)
        return Response(ConversationDetailSerializer(updated, context={"request": request}).data)


class GroupInviteCreateAPIView(APIView):
    """POST génère un lien d'invitation unique valable 7 jours."""

    permission_classes = [IsAuthenticated]

    def post(self, request, conversation_id):
        conversation = get_user_conversation(request.user, conversation_id)
        token = generate_group_invite_token(conversation, request.user)
        return Response({"invite_token": token, "expires_at": conversation.invite_expires_at})


class GroupInviteJoinAPIView(APIView):
    """POST rejoint un groupe via son token d'invitation."""

    permission_classes = [IsAuthenticated]

    def post(self, request, token):
        conversation = join_group_by_token(request.user, token)
        return Response(ConversationDetailSerializer(conversation, context={"request": request}).data)


class GroupListPageView(LoginRequiredMixin, View):
    """Page HTML listant les groupes de l'utilisateur + création rapide."""

    def get(self, request):
        groups = list_user_conversations(request.user, conv_type=ConversationType.GROUP)
        candidates = User.objects.filter(is_active=True, is_email_verified=True).exclude(pk=request.user.pk).order_by("display_name")[:50]
        return render(request, "chat/group_form.html", {"groups": groups, "candidates": candidates})

    def post(self, request):
        name = request.POST.get("name", "")
        member_ids = request.POST.getlist("member_ids")
        try:
            group = create_group(request.user, name=name, member_ids=member_ids)
        except DomainError as exc:
            messages.error(request, exc.message)
            return redirect("chat:group-list")
        messages.success(request, f"Groupe « {group.name} » créé.")
        return redirect(f"/chat/?c={group.id}")
