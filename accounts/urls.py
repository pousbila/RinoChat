"""URL routes de l'app accounts (auth, profil, paramètres, sécurité 2FA/ChatLock/RGPD/Bots, suppression)."""

from django.urls import path

from accounts.views.auth import (
    ConfirmEmailView,
    LoginPageView,
    LoginView,
    LogoutPageView,
    LogoutView,
    PasswordResetConfirmPageView,
    PasswordResetConfirmView,
    PasswordResetPageView,
    PasswordResetView,
    RegisterPageView,
    RegisterView,
    ResendOtpView,
    VerifyEmailOtpView,
)
from accounts.views.profile import ProfileAPIView, ProfilePageView, PublicHandleRedirectView
from accounts.views.security import (
    BotSendMessageAPIView,
    BotWebhookAPIView,
    ChatLockAPIView,
    DeviceSessionsAPIView,
    GdprExportDownloadView,
    SecurityPageView,
    TwoFactorAPIView,
)
from accounts.views.settings import (
    AccountDeletionAPIView,
    AccountDeletionPageView,
    SettingsAPIView,
    SettingsPageView,
)

app_name = "accounts"

urlpatterns = [
    path("register/", RegisterPageView.as_view(), name="register"),
    path("login/", LoginPageView.as_view(), name="login"),
    path("logout/", LogoutPageView.as_view(), name="logout"),
    path("password-reset/", PasswordResetPageView.as_view(), name="password_reset"),
    path("confirm-email/<uidb64>/<token>/", ConfirmEmailView.as_view(), name="confirm-email"),
    path("reset-password/<uidb64>/<token>/", PasswordResetConfirmPageView.as_view(), name="password-reset-confirm"),
    path("verify-otp/", VerifyEmailOtpView.as_view(), name="verify-otp"),
    path("resend-otp/", ResendOtpView.as_view(), name="resend-otp"),
    path("profile/", ProfilePageView.as_view(), name="profile"),
    path("u/<str:handle>/", PublicHandleRedirectView.as_view(), name="public-handle"),
    path("settings/", SettingsPageView.as_view(), name="settings"),
    path("security/", SecurityPageView.as_view(), name="security"),
    path("security/gdpr-export/", GdprExportDownloadView.as_view(), name="gdpr-export"),
    path("delete-account/", AccountDeletionPageView.as_view(), name="delete-account"),
    path("api/register/", RegisterView.as_view(), name="api-register"),
    path("api/login/", LoginView.as_view(), name="api-login"),
    path("api/logout/", LogoutView.as_view(), name="api-logout"),
    path("api/password-reset/", PasswordResetView.as_view(), name="api-password-reset"),
    path("api/password-reset/<uidb64>/<token>/", PasswordResetConfirmView.as_view(), name="api-password-reset-confirm"),
    path("api/profile/", ProfileAPIView.as_view(), name="api-profile"),
    path("api/settings/", SettingsAPIView.as_view(), name="api-settings"),
    path("api/security/2fa/", TwoFactorAPIView.as_view(), name="api-2fa"),
    path("api/security/chat-lock/", ChatLockAPIView.as_view(), name="api-chat-lock"),
    path("api/security/sessions/", DeviceSessionsAPIView.as_view(), name="api-sessions"),
    path("api/bots/", BotWebhookAPIView.as_view(), name="api-bots"),
    path("api/bots/send/", BotSendMessageAPIView.as_view(), name="api-bots-send"),
    path("api/delete-account/", AccountDeletionAPIView.as_view(), name="api-delete-account"),
]
