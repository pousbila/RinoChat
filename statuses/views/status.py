"""Vues API et HTML des statuts éphémères 24h."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from core.enums import StatusPrivacyMode, StatusType
from core.exceptions import DomainError, PermissionDeniedError
from statuses.models import Status
from statuses.serializers.status import StatusCreateSerializer, StatusSerializer, StatusViewSerializer
from statuses.services.status import (
    create_status,
    delete_status,
    hide_statuses_from_contact,
    list_status_viewers,
    list_visible_statuses,
    record_status_view,
    reply_to_status,
)


class StatusListCreateAPIView(APIView):
    """GET fil des statuts visibles / POST publier un statut éphémère 24h."""

    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get(self, request):
        statuses = list_visible_statuses(request.user)
        return Response(StatusSerializer(statuses, many=True, context={"request": request}).data)

    def post(self, request):
        serializer = StatusCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        st = create_status(
            request.user,
            status_type=data["type"],
            content=data.get("content"),
            media_file=data.get("media"),
            background_color=data.get("background_color"),
        )
        return Response(StatusSerializer(st, context={"request": request}).data, status=status.HTTP_201_CREATED)


class StatusViewAPIView(APIView):
    """POST marquer un statut comme vu / GET liste des viewers (auteur uniquement)."""

    permission_classes = [IsAuthenticated]

    def get(self, request, status_id):
        st = get_object_or_404(Status, pk=status_id)
        viewers = list_status_viewers(st, request.user)
        return Response(StatusViewSerializer(viewers, many=True).data)

    def post(self, request, status_id):
        st = get_object_or_404(Status, pk=status_id)
        view = record_status_view(st, request.user)
        if view is None:
            return Response({"status": "own_status"}, status=status.HTTP_200_OK)
        return Response(StatusViewSerializer(view).data, status=status.HTTP_201_CREATED)


class StatusHideContactAPIView(APIView):
    """POST masquer les statuts d'un contact."""

    permission_classes = [IsAuthenticated]

    def post(self, request, user_id):
        contact = get_object_or_404(User, pk=user_id)
        hide_statuses_from_contact(request.user, contact)
        return Response({"hidden_user_id": str(contact.id)}, status=status.HTTP_201_CREATED)


class StatusDeleteAPIView(APIView):
    """DELETE /api/statuses/<status_id>/ — suppression manuelle d'un statut actif par son auteur."""

    permission_classes = [IsAuthenticated]

    def delete(self, request, status_id):
        delete_status(request.user, status_id)
        return Response({"deleted": True})


class StatusReplyAPIView(APIView):
    """POST /api/statuses/<status_id>/reply/ — répondre ou réagir directement à un statut."""

    permission_classes = [IsAuthenticated]

    def post(self, request, status_id):
        msg = reply_to_status(request.user, status_id, request.data.get("content", ""))
        return Response({"message_id": str(msg.id), "conversation_id": str(msg.conversation_id)}, status=201)


class StatusFeedPageView(LoginRequiredMixin, View):
    """Page HTML du fil des statuts 24h façon WhatsApp + visionneuse interactive."""

    def get(self, request):
        all_statuses = list(list_visible_statuses(request.user).prefetch_related("views__viewer"))
        my_statuses = [s for s in all_statuses if s.user_id == request.user.pk]
        contact_statuses = [s for s in all_statuses if s.user_id != request.user.pk]

        # Regrouper par contact (ordre chronologique croissant pour la lecture story)
        groups_by_user: dict = {}
        for st in reversed(contact_statuses):
            entry = groups_by_user.setdefault(
                st.user_id,
                {
                    "user": st.user,
                    "statuses": [],
                    "has_unviewed": False,
                },
            )
            viewed_by_me = any(v.viewer_id == request.user.pk for v in st.views.all())
            if not viewed_by_me:
                entry["has_unviewed"] = True
            entry["statuses"].append(st)

        contact_groups = []
        for entry in groups_by_user.values():
            entry["latest"] = entry["statuses"][-1]
            entry["count"] = len(entry["statuses"])
            contact_groups.append(entry)
        contact_groups.sort(key=lambda g: g["latest"].created_at, reverse=True)

        def _serialize_story(st, is_mine: bool) -> dict:
            viewers = []
            if is_mine:
                viewers = [
                    {
                        "name": v.viewer.display_name,
                        "initials": v.viewer.initials,
                        "viewed_at": v.viewed_at.strftime("%H:%M"),
                    }
                    for v in st.views.all()
                    if v.viewer_id is not None
                ]
            return {
                "id": str(st.id),
                "type": st.type,
                "content": st.content or "",
                "media_url": st.media_url or "",
                "background_color": st.background_color or "",
                "created_at": st.created_at.strftime("%d/%m à %H:%M"),
                "is_mine": is_mine,
                "views_count": len(viewers) if is_mine else None,
                "viewers": viewers,
            }

        viewer_groups = []
        if my_statuses:
            ordered_mine = list(reversed(my_statuses))
            viewer_groups.append(
                {
                    "user_id": str(request.user.id),
                    "display_name": "Mon statut",
                    "initials": request.user.initials,
                    "avatar_url": request.user.avatar_url or "",
                    "is_mine": True,
                    "stories": [_serialize_story(s, True) for s in ordered_mine],
                }
            )
        for grp in contact_groups:
            u = grp["user"]
            viewer_groups.append(
                {
                    "user_id": str(u.id),
                    "display_name": u.display_name,
                    "initials": u.initials,
                    "avatar_url": u.avatar_url or "",
                    "is_mine": False,
                    "stories": [_serialize_story(s, False) for s in grp["statuses"]],
                }
            )

        return render(
            request,
            "statuses/status_feed.html",
            {
                "my_statuses": my_statuses,
                "contact_statuses": contact_statuses,
                "contact_groups": contact_groups,
                "viewer_groups": viewer_groups,
                "open_user_id": request.GET.get("u", ""),
            },
        )

    def post(self, request):
        action = request.POST.get("action", "create")
        try:
            if action == "delete_status":
                delete_status(request.user, request.POST.get("status_id"))
                messages.info(request, "Statut supprimé.")
            elif action == "reply_status":
                msg = reply_to_status(request.user, request.POST.get("status_id"), request.POST.get("content", ""))
                messages.success(request, "Réponse envoyée en message privé.")
                return redirect(f"/chat/?c={msg.conversation_id}")
            else:
                media = request.FILES.get("media")
                status_type = request.POST.get("type") or (StatusType.IMAGE if media else StatusType.TEXT)
                privacy_mode = request.POST.get("privacy_mode") or StatusPrivacyMode.CONTACTS
                create_status(
                    request.user,
                    status_type=status_type,
                    content=request.POST.get("content", ""),
                    media_file=media,
                    background_color=request.POST.get("background_color", ""),
                    privacy_mode=privacy_mode,
                )
                messages.success(request, "Statut publié pour 24 heures.")
        except (DomainError, PermissionDeniedError) as exc:
            messages.error(request, exc.message)
        return redirect("statuses:status-feed")
