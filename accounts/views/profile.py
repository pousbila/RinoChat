"""Vues API et HTML de consultation/édition du profil et lien public @handle."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views import View
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.serializers.profile import ProfileSerializer, ProfileUpdateSerializer
from accounts.services.profile import update_profile
from chat.services.conversation import get_or_create_direct_conversation
from core.enums import AvailabilityStatus
from core.exceptions import DomainError
from core.services.qrcode_gen import generate_qr_svg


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
                handle=data.get("handle"),
                bio=data.get("bio"),
                availability_status=data.get("availability_status"),
                status_message=data.get("status_message"),
                avatar_file=data.get("avatar"),
                avatar_url=data.get("avatar_url"),
            )
        except ValidationError as exc:
            errors = exc.message_dict if hasattr(exc, "message_dict") else {"non_field_errors": exc.messages}
            return Response({"errors": errors}, status=status.HTTP_400_BAD_REQUEST)
        return Response(ProfileSerializer(user).data)


class ProfilePageView(LoginRequiredMixin, View):
    """Page HTML d'édition du profil, @handle, lien partageable et disponibilité."""

    def _context(self, request, extra=None):
        public_link = None
        public_qr_svg = None
        if request.user.handle:
            public_link = request.build_absolute_uri(
                reverse("accounts:public-handle", kwargs={"handle": request.user.handle})
            )
            public_qr_svg = generate_qr_svg(public_link)
        ctx = {
            "profile_user": request.user,
            "availability_choices": AvailabilityStatus.choices,
            "public_handle_url": public_link,
            "public_qr_svg": public_qr_svg,
        }
        if extra:
            ctx.update(extra)
        return ctx

    def get(self, request):
        return render(request, "accounts/profile.html", self._context(request))

    def post(self, request):
        try:
            update_profile(
                request.user,
                display_name=request.POST.get("display_name"),
                handle=request.POST.get("handle"),
                bio=request.POST.get("bio"),
                availability_status=request.POST.get("availability_status"),
                status_message=request.POST.get("status_message"),
                avatar_file=request.FILES.get("avatar"),
            )
        except ValidationError as exc:
            errors = exc.message_dict if hasattr(exc, "message_dict") else {"non_field_errors": exc.messages}
            return render(request, "accounts/profile.html", self._context(request, {"errors": errors}))
        messages.success(request, "Profil mis à jour.")
        return redirect("accounts:profile")


class PublicHandleRedirectView(LoginRequiredMixin, View):
    """Ouvre directement une conversation 1-to-1 via le lien public /accounts/u/<handle>/."""

    def get(self, request, handle: str):
        target = get_object_or_404(User, handle__iexact=handle.strip().lstrip("@"), is_active=True)
        if target.pk == request.user.pk:
            return redirect("accounts:profile")
        try:
            conv = get_or_create_direct_conversation(request.user, target)
            return redirect(f"/chat/?c={conv.id}")
        except DomainError as exc:
            messages.error(request, exc.message)
            return redirect("chat-home")
