"""
URL routes de l'app accounts.

Toutes les routes sont préfixées par /api/accounts/ dans config/urls.py.

Routes disponibles :
  POST /api/accounts/register/ → inscription
  POST /api/accounts/login/    → connexion
  POST /api/accounts/logout/   → déconnexion
"""

from django.urls import path

from accounts.views.auth import LoginView, LogoutView, RegisterView
from accounts.views.auth import RegisterPageView, LoginPageView

app_name = "accounts"

urlpatterns = [
    # ── Vues HTML (templates Django) ────────────────────────────────
    # Pages web rendues côté serveur pour le navigateur
    path("register/", RegisterPageView.as_view(), name="register"),
    path("login/", LoginPageView.as_view(), name="login"),

    # ── API REST (JSON) ──────────────────────────────────────────────
    # Endpoints consommés par fetch() ou des clients externes
    path("api/register/", RegisterView.as_view(), name="api-register"),
    path("api/login/", LoginView.as_view(), name="api-login"),
    path("api/logout/", LogoutView.as_view(), name="api-logout"),
]
