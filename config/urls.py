"""Root URL configuration for RinoChat."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    # Routes HTML (templates Django) — accessibles via le navigateur
    path("accounts/", include("accounts.urls")),
    # Routes API REST (JSON) — accessibles via fetch() ou clients externes
    path("api/accounts/", include("accounts.urls")),
    path("api/chat/", include("chat.urls")),
    path("api/statuses/", include("statuses.urls")),
    path("api/communities/", include("communities.urls")),
    path("api/moderation/", include("moderation.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
