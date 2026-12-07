"""Vues API V2.2 pour les sous-canaux thématiques et le mode lent des communautés."""

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from chat.models import Conversation
from communities.models import Community
from communities.services.channels import (
    create_community_channel,
    list_community_channels,
    set_channel_slow_mode,
)


class CommunityChannelsAPIView(APIView):
    """GET/POST /api/communities/<id>/channels/ — sous-canaux (#annonces, #entraide…)."""

    permission_classes = [IsAuthenticated]

    def get(self, request, community_id):
        community = Community.objects.select_related("conversation").filter(pk=community_id).first()
        if community is None:
            return Response({"error": {"code": "not_found", "message": "Communauté introuvable."}}, status=404)
        channels = list_community_channels(community)
        return Response(
            {
                "results": [
                    {
                        "id": str(c.id),
                        "name": c.name,
                        "is_readonly_channel": c.is_readonly_channel,
                        "slow_mode_seconds": c.slow_mode_seconds,
                    }
                    for c in channels
                ]
            }
        )

    def post(self, request, community_id):
        community = Community.objects.filter(pk=community_id).first()
        if community is None:
            return Response({"error": {"code": "not_found", "message": "Communauté introuvable."}}, status=404)
        conv = create_community_channel(
            community,
            request.user,
            name=request.data.get("name", ""),
            is_readonly=bool(request.data.get("is_readonly", False)),
            slow_mode_seconds=int(request.data.get("slow_mode_seconds", 0) or 0),
        )
        return Response(
            {
                "id": str(conv.id),
                "name": conv.name,
                "is_readonly_channel": conv.is_readonly_channel,
                "slow_mode_seconds": conv.slow_mode_seconds,
            },
            status=status.HTTP_201_CREATED,
        )


class ChannelSlowModeAPIView(APIView):
    """PATCH /api/communities/channels/<conversation_id>/slow-mode/ — régler le mode lent."""

    permission_classes = [IsAuthenticated]

    def patch(self, request, conversation_id):
        conv = Conversation.objects.filter(pk=conversation_id).first()
        if conv is None:
            return Response({"error": {"code": "not_found", "message": "Canal introuvable."}}, status=404)
        updated = set_channel_slow_mode(conv, request.user, int(request.data.get("slow_mode_seconds", 0) or 0))
        return Response({"id": str(updated.id), "slow_mode_seconds": updated.slow_mode_seconds})
