"""Permissions objet de l'app chat (CONVENTIONS.md §7)."""

from rest_framework.permissions import BasePermission

from chat.models import ConversationParticipant


class IsConversationParticipant(BasePermission):
    """Autorise l'accès uniquement aux participants actifs de la conversation."""

    def has_object_permission(self, request, view, obj):
        return ConversationParticipant.objects.filter(
            conversation=obj,
            user=request.user,
            left_at__isnull=True,
        ).exists()
