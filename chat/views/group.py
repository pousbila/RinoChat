"""Vues API et HTML pour les groupes privés (création, membres, rôles, épinglage, invitation)."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views import View
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from chat.models import ConversationParticipant, Message
from chat.serializers.conversation import ConversationDetailSerializer, ConversationListSerializer
from chat.serializers.group import (
    GroupCreateSerializer,
    GroupMemberActionSerializer,
    GroupRoleUpdateSerializer,
    PinMessageSerializer,
)
from chat.serializers.participant import ParticipantSerializer
from chat.services.conversation import get_user_conversation, list_user_conversations, suggest_contacts_for_user
from chat.services.group import (
    add_group_member,
    create_group,
    generate_group_invite_token,
    join_group_by_token,
    pin_message,
    remove_group_member,
    update_member_role,
)
from core.enums import ConversationType, ParticipantRole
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
        candidates = [item["user"] for item in suggest_contacts_for_user(request.user, limit=30)]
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


class GroupMembersPageView(LoginRequiredMixin, View):
    """Page HTML de gestion des membres, rôles et lien d'invitation (7 jours) d'un groupe."""

    def get(self, request, conversation_id):
        try:
            group = get_user_conversation(request.user, conversation_id)
        except DomainError as exc:
            messages.error(request, exc.message)
            return redirect("chat:group-list")

        participants = list(
            ConversationParticipant.objects.filter(conversation=group, left_at__isnull=True)
            .select_related("user")
            .order_by("joined_at")
        )
        me = next((p for p in participants if p.user_id == request.user.pk), None)
        is_admin = bool(me and me.role == ParticipantRole.ADMIN)

        invite_url = None
        if group.invite_token and group.invite_expires_at and group.invite_expires_at > timezone.now():
            invite_url = request.build_absolute_uri(
                reverse("chat:group-join-page", kwargs={"token": group.invite_token})
            )

        return render(
            request,
            "chat/group_members.html",
            {
                "group": group,
                "participants": participants,
                "is_admin": is_admin,
                "invite_url": invite_url,
            },
        )

    def post(self, request, conversation_id):
        try:
            group = get_user_conversation(request.user, conversation_id)
        except DomainError as exc:
            messages.error(request, exc.message)
            return redirect("chat:group-list")

        action = request.POST.get("action")
        try:
            if action == "add_member":
                email = request.POST.get("email", "").strip()
                target = User.objects.filter(email__iexact=email, is_active=True).first()
                if target is None:
                    messages.error(request, "Aucun utilisateur actif trouvé avec cet email.")
                else:
                    add_group_member(group, request.user, target)
                    messages.success(request, f"{target.display_name} a été ajouté au groupe.")
            elif action == "remove_member":
                target = get_object_or_404(User, pk=request.POST.get("user_id"))
                remove_group_member(group, request.user, target)
                if target.pk == request.user.pk:
                    messages.success(request, f"Vous avez quitté « {group.name} ».")
                    return redirect("chat:group-list")
                messages.success(request, f"{target.display_name} a été retiré du groupe.")
            elif action == "set_role":
                target = get_object_or_404(User, pk=request.POST.get("user_id"))
                role = request.POST.get("role", ParticipantRole.MEMBER)
                update_member_role(group, request.user, target, role)
                messages.success(request, f"Rôle de {target.display_name} mis à jour.")
            elif action == "generate_invite":
                generate_group_invite_token(group, request.user)
                messages.success(request, "Lien d'invitation valable 7 jours généré.")
        except DomainError as exc:
            messages.error(request, exc.message)
        return redirect("chat:group-members", conversation_id=group.id)


class GroupJoinPageView(LoginRequiredMixin, View):
    """Rejoint un groupe via son lien d'invitation HTML puis ouvre la conversation."""

    def get(self, request, token):
        try:
            group = join_group_by_token(request.user, token)
            messages.success(request, f"Vous avez rejoint le groupe « {group.name} ».")
            return redirect(f"/chat/?c={group.id}")
        except DomainError as exc:
            messages.error(request, exc.message)
            return redirect("chat:group-list")
