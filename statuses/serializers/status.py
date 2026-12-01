"""Serializers DRF pour les statuts éphémères et leurs vues."""

from rest_framework import serializers

from core.enums import StatusType
from statuses.models import Status, StatusView


class StatusSerializer(serializers.ModelSerializer):
    """Sérialise un statut actif (compteur de vues exposé uniquement à l'auteur)."""

    user_id = serializers.UUIDField(source="user.id", read_only=True)
    user_display_name = serializers.CharField(source="user.display_name", read_only=True)
    user_initials = serializers.CharField(source="user.initials", read_only=True)
    user_avatar_url = serializers.URLField(source="user.avatar_url", read_only=True)
    views_count = serializers.SerializerMethodField()

    class Meta:
        model = Status
        fields = [
            "id",
            "user_id",
            "user_display_name",
            "user_initials",
            "user_avatar_url",
            "type",
            "content",
            "media_url",
            "background_color",
            "views_count",
            "expires_at",
            "created_at",
        ]

    def get_views_count(self, obj: Status):
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if user and obj.user_id == user.pk:
            return obj.views.count()
        return None


class StatusCreateSerializer(serializers.Serializer):
    type = serializers.ChoiceField(choices=StatusType.choices, default=StatusType.TEXT)
    content = serializers.CharField(max_length=700, required=False, allow_blank=True)
    media = serializers.FileField(required=False)
    background_color = serializers.CharField(max_length=20, required=False, allow_blank=True)


class StatusViewSerializer(serializers.ModelSerializer):
    viewer_id = serializers.UUIDField(source="viewer.id", read_only=True)
    viewer_name = serializers.CharField(source="viewer.display_name", read_only=True)
    viewer_initials = serializers.CharField(source="viewer.initials", read_only=True)

    class Meta:
        model = StatusView
        fields = ["id", "viewer_id", "viewer_name", "viewer_initials", "viewed_at"]
