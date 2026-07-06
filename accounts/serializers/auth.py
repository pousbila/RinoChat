"""Serializers d'authentification."""

from rest_framework import serializers


class RegisterSerializer(serializers.Serializer):
    """Valide le format des données d'inscription."""

    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, min_length=8, style={"input_type": "password"})
    display_name = serializers.CharField(min_length=2, max_length=50)


class LoginSerializer(serializers.Serializer):
    """Valide le format des données de connexion."""

    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, style={"input_type": "password"})


class PasswordResetRequestSerializer(serializers.Serializer):
    """Valide une demande de réinitialisation de mot de passe."""

    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    """Valide le nouveau mot de passe transmis avec un token signé."""

    password = serializers.CharField(write_only=True, min_length=8, style={"input_type": "password"})
