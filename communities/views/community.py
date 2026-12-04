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
from core.enums import CommunityCategory, CommunityRole, CommunityVisibility, MembershipStatus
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


class CommunityMembersPageView(LoginRequiredMixin, View):
    """Page HTML de gestion et modération des membres d'une communauté."""

    def get(self, request, community_id):
        community = get_object_or_404(Community.objects.select_related("owner", "conversation"), pk=community_id)
        all_members = list(
            CommunityMember.objects.filter(community=community)
            .select_related("user")
            .order_by("joined_at")
        )
        my_member = next((m for m in all_members if m.user_id == request.user.pk), None)
        is_owner = bool(my_member and my_member.role == CommunityRole.OWNER and my_member.membership_status == MembershipStatus.ACTIVE)
        is_moderator = bool(
            my_member
            and my_member.role in {CommunityRole.OWNER, CommunityRole.MODERATOR}
            and my_member.membership_status == MembershipStatus.ACTIVE
        )

        active_members = [m for m in all_members if m.membership_status == MembershipStatus.ACTIVE]
        pending_members = [m for m in all_members if m.membership_status == MembershipStatus.PENDING]

        return render(
            request,
            "communities/community_members.html",
            {
                "community": community,
                "active_members": active_members,
                "pending_members": pending_members,
                "my_member": my_member,
                "is_owner": is_owner,
                "is_moderator": is_moderator,
            },
        )

    def post(self, request, community_id):
        community = get_object_or_404(Community, pk=community_id)
        action = request.POST.get("action")
        target = get_object_or_404(User, pk=request.POST.get("user_id"))
        try:
            if action == "approve":
                approve_member(community, request.user, target)
                messages.success(request, f"{target.display_name} a été approuvé.")
            elif action == "set_role":
                role = request.POST.get("role", CommunityRole.MEMBER)
                update_community_member_role(community, request.user, target, role)
                messages.success(request, f"Rôle de {target.display_name} mis à jour.")
            elif action == "ban":
                remove_or_ban_member(community, request.user, target, ban=True)
                messages.success(request, f"{target.display_name} a été banni.")
            elif action == "remove":
                remove_or_ban_member(community, request.user, target, ban=False)
                if target.pk == request.user.pk:
                    messages.success(request, f"Vous avez quitté « {community.name} ».")
                    return redirect("communities:community-page")
                messages.success(request, f"{target.display_name} a été retiré.")
        except DomainError as exc:
            messages.error(request, exc.message)
        return redirect("communities:community-members-page", community_id=community.id)
