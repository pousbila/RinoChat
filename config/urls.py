"""Root URL configuration for RinoChat (V1 + V2 API v1, JWT, OpenAPI/Swagger, Calls & PWA)."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from accounts.views.security import BotSendMessageAPIView, BotWebhookAPIView, JWTLogoutAPIView
from chat.views.home import chat_home
from chat.views.interactions import CallsPageView
from core.views import health_check, manifest_json, offline_view, service_worker_js

api_v1_patterns = [
    path("auth/token/", TokenObtainPairView.as_view(), name="jwt-token-obtain"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="jwt-token-refresh"),
    path("auth/token/logout/", JWTLogoutAPIView.as_view(), name="jwt-token-logout"),
    path("bots/", BotWebhookAPIView.as_view(), name="v1-bots"),
    path("bots/send/", BotSendMessageAPIView.as_view(), name="v1-bots-send"),
    path("accounts/", include(("accounts.urls", "accounts"), namespace="v1-accounts")),
    path("chat/", include(("chat.urls", "chat"), namespace="v1-chat")),
    path("statuses/", include(("statuses.urls", "statuses"), namespace="v1-statuses")),
    path("communities/", include(("communities.urls", "communities"), namespace="v1-communities")),
    path("moderation/", include(("moderation.urls", "moderation"), namespace="v1-moderation")),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", health_check, name="health"),
    path("manifest.json", manifest_json, name="pwa-manifest"),
    path("sw.js", service_worker_js, name="pwa-sw"),
    path("offline/", offline_view, name="pwa-offline"),
    # Page d'accueil : redirige vers le login si non connecté
    path("", RedirectView.as_view(url="/accounts/login/", permanent=False)),
    # Pages principales
    path("chat/", chat_home, name="chat-home"),
    path("calls/", CallsPageView.as_view(), name="calls-page"),
    # Documentation OpenAPI 3 / Swagger UI / ReDoc
    path("api/schema/", SpectacularAPIView.as_view(), name="api-schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="api-schema"), name="api-docs"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="api-schema"), name="api-redoc"),
    # API versionnée v1 (Session + JWT Mobile)
    path("api/v1/", include(api_v1_patterns)),
    # Routes historiques V1 (rétrocompatibilité 100 %)
    path("accounts/", include("accounts.urls")),
    path("api/chat/", include("chat.urls")),
    path("api/statuses/", include("statuses.urls")),
    path("api/communities/", include("communities.urls")),
    path("api/moderation/", include("moderation.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
