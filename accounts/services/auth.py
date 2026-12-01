"""Services métier d'authentification."""

import hmac
import re
import secrets
import smtplib
from typing import Optional

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import BaseUserManager
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.http import HttpRequest
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from accounts.models import User

MAX_LOGIN_ATTEMPTS = 5
LOGIN_LOCK_MINUTES = 15
OTP_EXPIRY_MINUTES = 15


def _valider_mot_de_passe(password: str) -> None:
    """Valide la complexité du mot de passe selon le PRD."""
    if len(password) < 8:
        raise ValidationError({"password": "Le mot de passe doit contenir au moins 8 caractères."})
    if not re.search(r"[A-Z]", password):
        raise ValidationError({"password": "Le mot de passe doit contenir au moins une lettre majuscule."})
    if not re.search(r"[a-z]", password):
        raise ValidationError({"password": "Le mot de passe doit contenir au moins une lettre minuscule."})
    if not re.search(r"[0-9]", password):
        raise ValidationError({"password": "Le mot de passe doit contenir au moins un chiffre."})


def _normaliser_email(email: str) -> str:
    """Normalise et vérifie la présence de l'adresse email."""
    if not email or not email.strip():
        raise ValidationError({"email": "L'adresse email est obligatoire."})
    return BaseUserManager.normalize_email(email.strip())


def _absolute_url(request: Optional[HttpRequest], url_path: str) -> str:
    """Construit une URL absolue compatible tests, dev et production."""
    if request is not None:
        return request.build_absolute_uri(url_path)
    base_url = getattr(settings, "APP_BASE_URL", "http://testserver")
    return f"{base_url.rstrip('/')}{url_path}"


def _uid_token(user: User) -> tuple[str, str]:
    """Retourne l'identifiant signé et le token Django pour un utilisateur."""
    return (
        urlsafe_base64_encode(force_bytes(user.pk)),
        default_token_generator.make_token(user),
    )


def _get_user_from_token(uidb64: str, token: str) -> User:
    """Retrouve un utilisateur depuis uid/token ou lève une erreur métier."""
    try:
        user_id = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=user_id)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        raise ValidationError({"token": "Lien invalide ou expiré."})

    if not default_token_generator.check_token(user, token):
        raise ValidationError({"token": "Lien invalide ou expiré."})
    return user


def send_email_confirmation(user: User, request: Optional[HttpRequest] = None) -> None:
    """Envoie l'email de confirmation de compte."""
    uidb64, token = _uid_token(user)
    url_path = reverse("accounts:confirm-email", kwargs={"uidb64": uidb64, "token": token})
    confirmation_url = _absolute_url(request, url_path)
    send_mail(
        subject="Confirmez votre email RinoChat",
        message=(
            "Bienvenue sur RinoChat.\n\n"
            "Confirmez votre email avec ce lien :\n"
            f"{confirmation_url}\n\n"
            "Si vous n'avez pas créé de compte, ignorez cet email."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False,
    )


def create_user(email: str, password: str, display_name: str, request: Optional[HttpRequest] = None) -> User:
    """Crée un utilisateur et envoie son OTP de confirmation par email."""
    email = _normaliser_email(email)
    if User.objects.filter(email=email).exists():
        raise ValidationError({"email": "Un compte avec cet email existe déjà."})
    if not display_name or not display_name.strip():
        raise ValidationError({"display_name": "Le nom d'affichage est obligatoire."})
    _valider_mot_de_passe(password)

    user = User.objects.create_user(
        username=email,
        email=email,
        password=password,
        display_name=display_name.strip(),
        is_email_verified=False,
        is_active=True,
    )
    send_email_otp(user)
    return user


def send_email_otp(user: User) -> str:
    """Génère un OTP à 6 chiffres, le stocke et l'envoie par email.

    Retourne l'OTP en clair (utile pour les tests).
    Lève ValidationError si l'envoi SMTP échoue.
    """
    otp = f"{secrets.randbelow(1_000_000):06d}"
    user.email_otp = otp
    user.email_otp_expires_at = timezone.now() + timezone.timedelta(minutes=OTP_EXPIRY_MINUTES)
    user.save(update_fields=["email_otp", "email_otp_expires_at"])
    try:
        send_mail(
            subject="Votre code de confirmation RinoChat",
            message=(
                f"Bonjour {user.display_name},\n\n"
                f"Votre code de confirmation est :\n\n"
                f"    {otp}\n\n"
                f"Ce code est valable {OTP_EXPIRY_MINUTES} minutes.\n"
                "Si vous n'avez pas créé de compte, ignorez cet email."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        )
    except smtplib.SMTPAuthenticationError:
        raise ValidationError({"email": "Erreur de configuration email. Contactez l'administrateur."})
    except Exception:
        raise ValidationError({"email": "Impossible d'envoyer l'email. Réessayez dans quelques instants."})
    return otp


def verify_email_otp(user: User, otp: str) -> User:
    """Vérifie l'OTP saisi et active le compte si correct.

    Lève ValidationError si l'OTP est invalide ou expiré.
    """
    if not user.email_otp or not user.email_otp_expires_at:
        raise ValidationError({"otp": "Aucun code en attente. Veuillez vous réinscrire."})
    if timezone.now() > user.email_otp_expires_at:
        raise ValidationError({"otp": "Code expiré. Cliquez sur \"Renvoyer\" pour en obtenir un nouveau."})
    if not hmac.compare_digest(otp.strip(), user.email_otp):
        raise ValidationError({"otp": "Code incorrect."})

    user.is_email_verified = True
    user.email_otp = None
    user.email_otp_expires_at = None
    user.save(update_fields=["is_email_verified", "email_otp", "email_otp_expires_at"])
    return user


def confirm_email(uidb64: str, token: str) -> User:
    """Valide l'adresse email associée au lien signé."""
    user = _get_user_from_token(uidb64, token)
    if not user.is_email_verified:
        user.is_email_verified = True
        user.login_failed_attempts = 0
        user.login_locked_until = None
        user.save(update_fields=["is_email_verified", "login_failed_attempts", "login_locked_until"])
    return user


def _enregistrer_echec_connexion(user: Optional[User]) -> None:
    """Incrémente les échecs et verrouille le compte au seuil PRD."""
    if user is None:
        return
    user.login_failed_attempts += 1
    update_fields = ["login_failed_attempts"]
    if user.login_failed_attempts >= MAX_LOGIN_ATTEMPTS:
        user.login_locked_until = timezone.now() + timezone.timedelta(minutes=LOGIN_LOCK_MINUTES)
        update_fields.append("login_locked_until")
    user.save(update_fields=update_fields)


def login_user(request: HttpRequest, email: str, password: str) -> User:
    """Authentifie un utilisateur, applique le verrouillage et ouvre la session."""
    email = _normaliser_email(email)
    user_for_lock = User.objects.filter(email=email).first()

    if user_for_lock and user_for_lock.login_locked_until:
        if user_for_lock.login_locked_until > timezone.now():
            raise ValidationError({"non_field_errors": "Compte temporairement verrouillé. Réessayez plus tard."})
        user_for_lock.login_failed_attempts = 0
        user_for_lock.login_locked_until = None
        user_for_lock.save(update_fields=["login_failed_attempts", "login_locked_until"])

    user = authenticate(request, username=email, password=password)
    if user is None:
        _enregistrer_echec_connexion(user_for_lock)
        raise ValidationError({"non_field_errors": "Email ou mot de passe incorrect."})

    if not user.is_email_verified:
        raise ValidationError({"email": "Veuillez confirmer votre email avant de vous connecter."})

    if user.login_failed_attempts or user.login_locked_until:
        user.login_failed_attempts = 0
        user.login_locked_until = None
        user.save(update_fields=["login_failed_attempts", "login_locked_until"])

    login(request, user)
    return user


def logout_user(request: HttpRequest) -> None:
    """Ferme la session de l'utilisateur connecté."""
    logout(request)


def request_password_reset(email: str, request: Optional[HttpRequest] = None) -> None:
    """Envoie un lien de reset sans révéler si l'email existe."""
    email = _normaliser_email(email)
    user = User.objects.filter(email=email, is_active=True).first()
    if user is None:
        return

    uidb64, token = _uid_token(user)
    url_path = reverse("accounts:password-reset-confirm", kwargs={"uidb64": uidb64, "token": token})
    reset_url = _absolute_url(request, url_path)
    try:
        send_mail(
            subject="Reinitialisation de votre mot de passe RinoChat",
            message=(
                "Vous avez demandé à réinitialiser votre mot de passe.\n\n"
                "Utilisez ce lien valable 1 heure :\n"
                f"{reset_url}\n\n"
                "Si vous n'êtes pas à l'origine de cette demande, ignorez cet email."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        )
    except Exception:
        pass  # Ne pas révéler si l'email existe en cas d'échec SMTP


def reset_password(uidb64: str, token: str, password: str) -> User:
    """Change le mot de passe via un lien signé à usage unique."""
    _valider_mot_de_passe(password)
    user = _get_user_from_token(uidb64, token)
    user.set_password(password)
    user.login_failed_attempts = 0
    user.login_locked_until = None
    user.save(update_fields=["password", "login_failed_attempts", "login_locked_until"])
    try:
        send_mail(
            subject="Votre mot de passe RinoChat a été modifié",
            message="Votre mot de passe RinoChat vient d'être modifié.",
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=True,
        )
    except Exception:
        pass
    return user
