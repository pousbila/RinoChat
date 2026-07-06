"""URL routes de l'app accounts."""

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
    path("api/register/", RegisterView.as_view(), name="api-register"),
    path("api/login/", LoginView.as_view(), name="api-login"),
    path("api/logout/", LogoutView.as_view(), name="api-logout"),
    path("api/password-reset/", PasswordResetView.as_view(), name="api-password-reset"),
    path("api/password-reset/<uidb64>/<token>/", PasswordResetConfirmView.as_view(), name="api-password-reset-confirm"),
]
