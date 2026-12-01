"""Vues API et HTML des communautés (découverte, création, adhésion, modération)."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from communities.models import Community, CommunityMember
from communities.serializers.community import (
    CommunityCreateSerializer,
    CommunityMemberSerializer,
    CommunityRoleSerializer,
    CommunitySerializer,
)
from communities.services.community import (
    approve_member,
    create_community,
    discover_communities,
    join_community,
    remove_or_ban_member,
    update_community_member_role,
)
from core.enums import CommunityCategory, CommunityVisibility, MembershipStatus
from core.exceptions import DomainError


class CommunityListCreateAPIView(APIView):
    """GET découverte des communautés / POST créer une communauté."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        q = request.query_params.get("q", "")
        cat = request.query_params.get("category", "")
        qs = discover_communities(query=q, category=cat)
        return Response(CommunitySerializer(qs, many=True).data)

    def post(self, request):
        serializer = CommunityCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        community = create_community(request.user, **serializer.validated_data)
        return Response(CommunitySerializer(community).data, status=status.HTTP_201_CREATED)


class CommunityJoinAPIView(APIView):
    """POST rejoindre une communauté publique ou demander l'accès à une privée."""

    permission_classes = [IsAuthenticated]

    def post(self, request, community_id):
        community = get_object_or_404(Community, pk=community_id)
        member = join_community(community, request.user)
        return Response(CommunityMemberSerializer(member).data, status=status.HTTP_201_CREATED)


class CommunityMemberListAPIView(APIView):
    """GET membres d'une communauté."""

    permission_classes = [IsAuthenticated]

    def get(self, request, community_id):
        community = get_object_or_404(Community, pk=community_id)
        members = CommunityMember.objects.filter(community=community).select_related("user").order_by("joined_at")
        return Response(CommunityMemberSerializer(members, many=True).data)


class CommunityMemberApproveAPIView(APIView):
    """POST approuver une demande en attente."""

    permission_classes = [IsAuthenticated]

    def post(self, request, community_id, user_id):
        community = get_object_or_404(Community, pk=community_id)
        target = get_object_or_404(User, pk=user_id)
        member = approve_member(community, request.user, target)
        return Response(CommunityMemberSerializer(member).data)


class CommunityMemberDetailAPIView(APIView):
    """PATCH modifier le rôle / DELETE quitter, exclure ou bannir (?ban=1)."""

    permission_classes = [IsAuthenticated]

    def patch(self, request, community_id, user_id):
        community = get_object_or_404(Community, pk=community_id)
        target = get_object_or_404(User, pk=user_id)
        serializer = CommunityRoleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        member = update_community_member_role(community, request.user, target, serializer.validated_data["role"])
        return Response(CommunityMemberSerializer(member).data)

    def delete(self, request, community_id, user_id):
        community = get_object_or_404(Community, pk=community_id)
        target = get_object_or_404(User, pk=user_id)
        ban = request.query_params.get("ban") in {"1", "true", "True"}
        remove_or_ban_member(community, request.user, target, ban=ban)
        return Response(status=status.HTTP_204_NO_CONTENT)


class CommunityListPageView(LoginRequiredMixin, View):
    """Page HTML découverte + création de communautés."""

    def get(self, request):
        q = request.GET.get("q", "").strip()
        cat = request.GET.get("category", "").strip()
        communities = list(discover_communities(query=q, category=cat))
        my_memberships = {
            m.community_id: m.membership_status
            for m in CommunityMember.objects.filter(user=request.user)
        }
        for comm in communities:
            comm.user_membership_status = my_memberships.get(comm.id)
        return render(
            request,
            "communities/community_list.html",
            {
                "communities": communities,
                "categories": CommunityCategory.choices,
                "visibilities": CommunityVisibility.choices,
                "selected_category": cat,
                "search_query": q,
            },
        )

    def post(self, request):
        action = request.POST.get("action", "create")
        try:
            if action == "join":
                community = get_object_or_404(Community, pk=request.POST.get("community_id"))
                member = join_community(community, request.user)
                if member.membership_status == MembershipStatus.ACTIVE:
                    messages.success(request, f"Vous avez rejoint « {community.name} ».")
                    return redirect(f"/chat/?c={community.conversation_id}")
                messages.info(request, f"Demande d'adhésion envoyée à « {community.name} ».")
            else:
                community = create_community(
                    request.user,
                    name=request.POST.get("name", ""),
                    description=request.POST.get("description", ""),
                    category=request.POST.get("category", CommunityCategory.OTHER),
                    visibility=request.POST.get("visibility", CommunityVisibility.PUBLIC),
                )
                messages.success(request, f"Communauté « {community.name} » créée.")
                return redirect(f"/chat/?c={community.conversation_id}")
        except DomainError as exc:
            messages.error(request, exc.message)
        return redirect("communities:community-page")
