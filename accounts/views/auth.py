"""Vues fines d'authentification."""

import json

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils.decorators import method_decorator
from django.views import View
from django_ratelimit.decorators import ratelimit
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.serializers.auth import (
    LoginSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    RegisterSerializer,
)
from accounts.services.auth import (
    confirm_email,
    create_user,
    login_user,
    logout_user,
    request_password_reset,
    reset_password,
    send_email_otp,
    verify_email_otp,
)


def _errors(error: ValidationError) -> dict:
    """Normalise les ValidationError Django pour les réponses JSON."""
    if hasattr(error, "message_dict"):
        return error.message_dict
    return {"non_field_errors": error.messages}


@method_decorator(ratelimit(key="ip", rate="5/m", method="POST", block=True), name="dispatch")
class RegisterView(APIView):
    """Endpoint JSON d'inscription."""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user = create_user(
                email=serializer.validated_data["email"],
                password=serializer.validated_data["password"],
                display_name=serializer.validated_data["display_name"],
                request=request,
            )
        except ValidationError as exc:
            return Response({"errors": _errors(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            {
                "message": "Compte créé. Vérifiez votre email pour l'activer.",
                "user": {
                    "id": str(user.id),
                    "email": user.email,
                    "display_name": user.display_name,
                    "is_email_verified": user.is_email_verified,
                },
            },
            status=status.HTTP_201_CREATED,
        )


@method_decorator(ratelimit(key="ip", rate="20/m", method="POST", block=True), name="dispatch")
class LoginView(APIView):
    """Endpoint JSON de connexion."""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user = login_user(
                request=request,
                email=serializer.validated_data["email"],
                password=serializer.validated_data["password"],
            )
        except ValidationError as exc:
            return Response({"errors": _errors(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            {
                "message": "Connexion réussie.",
                "user": {
                    "id": str(user.id),
                    "email": user.email,
                    "display_name": user.display_name,
                },
            },
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    """Endpoint JSON de déconnexion."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        logout_user(request)
        return Response({"message": "Déconnexion réussie."}, status=status.HTTP_200_OK)


class ConfirmEmailView(APIView):
    """Valide l'adresse email depuis un lien signé."""

    permission_classes = [AllowAny]

    def get(self, request, uidb64, token):
        try:
            user = confirm_email(uidb64=uidb64, token=token)
        except ValidationError as exc:
            return Response({"errors": _errors(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {"message": "Email confirmé.", "user": {"id": str(user.id), "email": user.email}},
            status=status.HTTP_200_OK,
        )


@method_decorator(ratelimit(key="ip", rate="5/m", method="POST", block=True), name="dispatch")
class PasswordResetView(APIView):
    """Endpoint JSON de demande de réinitialisation."""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        request_password_reset(email=serializer.validated_data["email"], request=request)
        return Response(
            {"message": "Si cet email existe, un lien de réinitialisation a été envoyé."},
            status=status.HTTP_200_OK,
        )


class PasswordResetConfirmView(APIView):
    """Endpoint JSON de confirmation de réinitialisation."""

    permission_classes = [AllowAny]

    def post(self, request, uidb64, token):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            reset_password(uidb64=uidb64, token=token, password=serializer.validated_data["password"])
        except ValidationError as exc:
            return Response({"errors": _errors(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"message": "Mot de passe modifié."}, status=status.HTTP_200_OK)


class LogoutPageView(View):
    """Vue HTML de déconnexion."""

    def post(self, request):
        logout_user(request)
        return redirect("/accounts/login/")


@method_decorator(ratelimit(key="ip", rate="5/m", method="POST", block=True), name="dispatch")
class RegisterPageView(View):
    """Vue HTML d'inscription."""

    def get(self, request):
        if request.user.is_authenticated:
            return redirect("/chat/")
        return render(request, "accounts/register.html")

    def post(self, request):
        email = request.POST.get("email", "")
        password = request.POST.get("password", "")
        display_name = request.POST.get("display_name", "")
        serializer = RegisterSerializer(data={"email": email, "password": password, "display_name": display_name})
        if not serializer.is_valid():
            return render(request, "accounts/register.html", {"errors": serializer.errors, "form_data": {"email": email, "display_name": display_name}})
        try:
            user = create_user(
                email=serializer.validated_data["email"],
                password=serializer.validated_data["password"],
                display_name=serializer.validated_data["display_name"],
            )
        except ValidationError as exc:
            errors = _errors(exc)
            # Si le compte est créé mais l'envoi OTP a échoué, on redirige quand même
            if "email" in errors and "configuration" in str(errors["email"]).lower():
                try:
                    user = User.objects.get(email=serializer.validated_data["email"])
                    request.session["pending_otp_email"] = user.email
                    return redirect("/accounts/verify-otp/")
                except User.DoesNotExist:
                    pass
            return render(request, "accounts/register.html", {"errors": errors, "form_data": {"email": email, "display_name": display_name}})
        request.session["pending_otp_email"] = user.email
        return redirect("/accounts/verify-otp/")


class VerifyEmailOtpView(View):
    """Page dédiée de saisie du code OTP."""

    def _get_email(self, request):
        return request.session.get("pending_otp_email")

    def get(self, request):
        email = self._get_email(request)
        if not email:
            return redirect("/accounts/register/")
        return render(request, "accounts/verify_otp.html", {"otp_email": email})

    def post(self, request):
        email = self._get_email(request)
        if not email:
            return redirect("/accounts/register/")
        otp = request.POST.get("otp", "").strip()
        try:
            user = User.objects.get(email=email)
            verify_email_otp(user, otp)
        except User.DoesNotExist:
            return redirect("/accounts/register/")
        except ValidationError as exc:
            return render(request, "accounts/verify_otp.html", {"otp_email": email, "otp_errors": _errors(exc)})
        del request.session["pending_otp_email"]
        messages.success(request, "Email confirmé ! Vous pouvez maintenant vous connecter.")
        return redirect("/accounts/login/")


class ResendOtpView(View):
    """Renvoie un nouvel OTP à l'email en attente."""

    def post(self, request):
        email = request.session.get("pending_otp_email")
        if not email:
            return redirect("/accounts/register/")
        try:
            user = User.objects.get(email=email)
            send_email_otp(user)
        except User.DoesNotExist:
            return redirect("/accounts/register/")
        return render(request, "accounts/verify_otp.html", {"otp_email": email, "otp_resent": True})


@method_decorator(ratelimit(key="ip", rate="20/m", method="POST", block=True), name="dispatch")
class LoginPageView(View):
    """Vue HTML de connexion."""

    def get(self, request):
        if request.user.is_authenticated:
            return redirect("/chat/")
        return render(request, "accounts/login.html")

    def post(self, request):
        email = request.POST.get("email", "")
        password = request.POST.get("password", "")
        serializer = LoginSerializer(data={"email": email, "password": password})
        if not serializer.is_valid():
            return render(request, "accounts/login.html", {"errors": serializer.errors, "form_data": {"email": email}})
        try:
            login_user(request=request, email=serializer.validated_data["email"], password=serializer.validated_data["password"])
        except ValidationError as exc:
            errors = _errors(exc)
            # Email non vérifié : renvoyer un OTP et rediriger vers la page de confirmation
            if "email" in errors and "confirmer" in str(errors["email"]).lower():
                try:
                    user = User.objects.get(email=serializer.validated_data["email"])
                    send_email_otp(user)
                except User.DoesNotExist:
                    pass
                except ValidationError:
                    pass  # Échec SMTP : on redirige quand même vers la page OTP
                request.session["pending_otp_email"] = serializer.validated_data["email"]
                return redirect("/accounts/verify-otp/")
            return render(request, "accounts/login.html", {"errors": errors, "form_data": {"email": email}})
        return redirect("/chat/")


@method_decorator(ratelimit(key="ip", rate="5/m", method="POST", block=True), name="dispatch")
class PasswordResetPageView(View):
    """Vue HTML de demande de réinitialisation."""

    def get(self, request):
        return render(request, "accounts/password_reset.html")

    def post(self, request):
        email = request.POST.get("email", "")
        serializer = PasswordResetRequestSerializer(data={"email": email})
        if serializer.is_valid():
            request_password_reset(email=serializer.validated_data["email"], request=request)
        messages.success(request, "Si cet email existe, un lien de réinitialisation a été envoyé.")
        return redirect("/accounts/login/")


class PasswordResetConfirmPageView(View):
    """Vue HTML et JSON du changement de mot de passe depuis le lien."""

    def get(self, request, uidb64, token):
        return render(request, "accounts/password_reset_confirm.html", {"uidb64": uidb64, "token": token})

    def post(self, request, uidb64, token):
        if request.content_type == "application/json":
            payload = json.loads(request.body.decode("utf-8") or "{}")
            password = payload.get("password", "")
        else:
            password = request.POST.get("password", "")
        serializer = PasswordResetConfirmSerializer(data={"password": password})
        if not serializer.is_valid():
            if request.content_type == "application/json":
                return JsonResponse({"errors": serializer.errors}, status=400)
            return render(request, "accounts/password_reset_confirm.html", {"errors": serializer.errors, "uidb64": uidb64, "token": token})
        try:
            reset_password(uidb64=uidb64, token=token, password=serializer.validated_data["password"])
        except ValidationError as exc:
            if request.content_type == "application/json":
                return JsonResponse({"errors": _errors(exc)}, status=400)
            return render(request, "accounts/password_reset_confirm.html", {"errors": _errors(exc), "uidb64": uidb64, "token": token})
        if request.content_type == "application/json":
            return JsonResponse({"message": "Mot de passe modifié."})
        messages.success(request, "Mot de passe modifié. Vous pouvez vous connecter.")
        return redirect("/accounts/login/")
