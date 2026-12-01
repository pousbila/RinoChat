"""Serializers DRF pour les groupes privés."""

from rest_framework import serializers


class GroupCreateSerializer(serializers.Serializer):
    """Validation de format pour la création d'un groupe."""

    name = serializers.CharField(min_length=1, max_length=100)
    member_ids = serializers.ListField(child=serializers.UUIDField(), required=False, default=list)


class GroupMemberActionSerializer(serializers.Serializer):
    """Validation de format pour l'ajout d'un membre."""

    user_id = serializers.UUIDField()


class GroupRoleUpdateSerializer(serializers.Serializer):
    """Validation de format pour la modification du rôle d'un membre."""

    role = serializers.ChoiceField(choices=["admin", "member"])


class PinMessageSerializer(serializers.Serializer):
    """Validation de format pour épingler/désépingler un message."""

    message_id = serializers.UUIDField(allow_null=True, required=False)
