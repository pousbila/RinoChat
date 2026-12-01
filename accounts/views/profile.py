"""Vues API et HTML de consultation et édition du profil utilisateur."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.views import View
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.serializers.profile import ProfileSerializer, ProfileUpdateSerializer
from accounts.services.profile import update_profile


class ProfileAPIView(APIView):
    """GET / PATCH profil de l'utilisateur authentifié."""

    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get(self, request):
        return Response(ProfileSerializer(request.user).data)

    def patch(self, request):
        serializer = ProfileUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            user = update_profile(
                request.user,
                display_name=data.get("display_name"),
                bio=data.get("bio"),
                avatar_file=data.get("avatar"),
                avatar_url=data.get("avatar_url"),
            )
        except ValidationError as exc:
            errors = exc.message_dict if hasattr(exc, "message_dict") else {"non_field_errors": exc.messages}
            return Response({"errors": errors}, status=status.HTTP_400_BAD_REQUEST)
        return Response(ProfileSerializer(user).data)


class ProfilePageView(LoginRequiredMixin, View):
    """Page HTML d'édition du profil."""

    def get(self, request):
        return render(request, "accounts/profile.html", {"profile_user": request.user})

    def post(self, request):
        try:
            update_profile(
                request.user,
                display_name=request.POST.get("display_name"),
                bio=request.POST.get("bio"),
                avatar_file=request.FILES.get("avatar"),
            )
        except ValidationError as exc:
            errors = exc.message_dict if hasattr(exc, "message_dict") else {"non_field_errors": exc.messages}
            return render(request, "accounts/profile.html", {"profile_user": request.user, "errors": errors})
        messages.success(request, "Profil mis à jour.")
        return redirect("accounts:profile")
