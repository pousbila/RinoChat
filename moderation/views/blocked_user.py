"""Vues API et HTML de gestion des utilisateurs bloqués."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from core.exceptions import DomainError
from moderation.serializers.blocked_user import BlockedUserSerializer, BlockUserInputSerializer
from moderation.services.blocking import block_user, list_blocked_users, unblock_user


class BlockedUserListCreateAPIView(APIView):
    """GET liste des utilisateurs bloqués / POST bloquer un utilisateur."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        blocks = list_blocked_users(request.user)
        return Response(BlockedUserSerializer(blocks, many=True).data)

    def post(self, request):
        serializer = BlockUserInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target = get_object_or_404(User, pk=serializer.validated_data["user_id"])
        block = block_user(request.user, target)
        return Response(BlockedUserSerializer(block).data, status=status.HTTP_201_CREATED)


class UnblockUserAPIView(APIView):
    """DELETE débloquer un utilisateur."""

    permission_classes = [IsAuthenticated]

    def delete(self, request, user_id):
        target = get_object_or_404(User, pk=user_id)
        unblock_user(request.user, target)
        return Response(status=status.HTTP_204_NO_CONTENT)


class BlockedUsersPageView(LoginRequiredMixin, View):
    """Page HTML listant et gérant les utilisateurs bloqués."""

    def get(self, request):
        blocks = list_blocked_users(request.user)
        return render(request, "moderation/blocked_users.html", {"blocked_users": blocks})

    def post(self, request):
        action = request.POST.get("action", "unblock")
        user_id = request.POST.get("user_id")
        if user_id:
            target = get_object_or_404(User, pk=user_id)
            if action == "block":
                try:
                    block_user(request.user, target)
                    messages.success(request, f"{target.display_name} a été bloqué.")
                except DomainError as exc:
                    messages.error(request, exc.message)
            else:
                unblock_user(request.user, target)
                messages.success(request, f"{target.display_name} a été débloqué.")
        return redirect("moderation:blocked-users-page")
