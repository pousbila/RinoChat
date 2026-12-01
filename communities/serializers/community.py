"""Serializers DRF pour les communautés."""

from rest_framework import serializers

from communities.models import Community, CommunityMember
from core.enums import CommunityCategory, CommunityVisibility


class CommunitySerializer(serializers.ModelSerializer):
    """Sérialise une communauté avec son canal général et le nombre de membres actifs."""

    owner_id = serializers.UUIDField(source="owner.id", read_only=True)
    owner_name = serializers.CharField(source="owner.display_name", read_only=True)
    conversation_id = serializers.UUIDField(source="conversation.id", read_only=True)
    active_members_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Community
        fields = [
            "id",
            "name",
            "description",
            "category",
            "visibility",
            "avatar_url",
            "owner_id",
            "owner_name",
            "conversation_id",
            "max_members",
            "active_members_count",
            "created_at",
        ]


class CommunityCreateSerializer(serializers.Serializer):
    name = serializers.CharField(min_length=2, max_length=100)
    description = serializers.CharField(min_length=2, max_length=500)
    category = serializers.ChoiceField(choices=CommunityCategory.choices, default=CommunityCategory.OTHER)
    visibility = serializers.ChoiceField(choices=CommunityVisibility.choices, default=CommunityVisibility.PUBLIC)


class CommunityMemberSerializer(serializers.ModelSerializer):
    user_id = serializers.UUIDField(source="user.id", read_only=True)
    display_name = serializers.CharField(source="user.display_name", read_only=True)
    initials = serializers.CharField(source="user.initials", read_only=True)

    class Meta:
        model = CommunityMember
        fields = ["id", "user_id", "display_name", "initials", "role", "membership_status", "joined_at"]


class CommunityRoleSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=["moderator", "member"])
