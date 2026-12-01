"""Root URL configuration for RinoChat."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

from chat.views.home import chat_home
from core.views import health_check

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", health_check, name="health"),
    # Page d'accueil : redirige vers le login si non connecté
    path("", RedirectView.as_view(url="/accounts/login/", permanent=False)),
    # Page d'accueil du chat (après connexion)
    path("chat/", chat_home, name="chat-home"),
    # Toutes les routes accounts (HTML + API) dans un seul include
    # HTML : /accounts/register/, /accounts/login/
    # API  : /accounts/api/register/, /accounts/api/login/, /accounts/api/logout/
    path("accounts/", include("accounts.urls")),
    path("api/chat/", include("chat.urls")),
    path("api/statuses/", include("statuses.urls")),
    path("api/communities/", include("communities.urls")),
    path("api/moderation/", include("moderation.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
