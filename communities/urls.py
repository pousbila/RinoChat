"""Routes de l'app communities (API + sous-canaux + mode lent + page HTML découverte)."""

from django.urls import path

from communities.views.channels import ChannelSlowModeAPIView, CommunityChannelsAPIView
from communities.views.community import (
    CommunityJoinAPIView,
    CommunityListCreateAPIView,
    CommunityListPageView,
    CommunityMemberApproveAPIView,
    CommunityMemberDetailAPIView,
    CommunityMemberListAPIView,
    CommunityMembersPageView,
)

app_name = "communities"

urlpatterns = [
    path("", CommunityListCreateAPIView.as_view(), name="community-list"),
    path("<uuid:community_id>/join/", CommunityJoinAPIView.as_view(), name="community-join"),
    path("<uuid:community_id>/channels/", CommunityChannelsAPIView.as_view(), name="community-channels"),
    path("channels/<uuid:conversation_id>/slow-mode/", ChannelSlowModeAPIView.as_view(), name="channel-slow-mode"),
    path("<uuid:community_id>/members/", CommunityMemberListAPIView.as_view(), name="community-members"),
    path("<uuid:community_id>/members/page/", CommunityMembersPageView.as_view(), name="community-members-page"),
    path("<uuid:community_id>/members/<uuid:user_id>/approve/", CommunityMemberApproveAPIView.as_view(), name="community-member-approve"),
    path("<uuid:community_id>/members/<uuid:user_id>/", CommunityMemberDetailAPIView.as_view(), name="community-member-detail"),
    path("discover/", CommunityListPageView.as_view(), name="community-page"),
]
