"""Vues système transverses : santé (/health/) et PWA (/manifest.json, /sw.js, /offline/)."""

from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.db import connection
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render


def health_check(request):
    """Retourne 200 si DB et cache répondent, sinon 503."""
    checks = {"database": "ok", "cache": "ok"}
    http_status = 200

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        checks["database"] = "error"
        http_status = 503

    try:
        cache.set("health_check_ping", "1", timeout=5)
        if cache.get("health_check_ping") != "1":
            raise RuntimeError("cache mismatch")
    except Exception:
        checks["cache"] = "error"
        http_status = 503

    return JsonResponse({"status": "ok" if http_status == 200 else "degraded", "checks": checks}, status=http_status)


def manifest_json(request):
    """Manifeste PWA installable RinoChat (icônes Vesica, thème Cyan)."""
    return JsonResponse(
        {
            "name": "RinoChat",
            "short_name": "RinoChat",
            "description": "Messagerie temps réel rapide, épurée et respectueuse de la vie privée.",
            "start_url": "/chat/",
            "scope": "/",
            "display": "standalone",
            "background_color": "#0A161A",
            "theme_color": "#00A8C6",
            "icons": [
                {
                    "src": "/static/img/logo.svg",
                    "sizes": "any",
                    "type": "image/svg+xml",
                    "purpose": "any maskable",
                },
                {
                    "src": "/static/img/favicon.svg",
                    "sizes": "any",
                    "type": "image/svg+xml",
                },
            ],
        },
        content_type="application/manifest+json",
    )


def service_worker_js(request):
    """Sert le Service Worker PWA à la racine (scope '/')."""
    sw_path = Path(settings.BASE_DIR) / "static" / "js" / "sw.js"
    content = sw_path.read_text(encoding="utf-8") if sw_path.exists() else ""
    response = HttpResponse(content, content_type="application/javascript; charset=utf-8")
    response["Service-Worker-Allowed"] = "/"
    response["Cache-Control"] = "no-cache"
    return response


def offline_view(request):
    """Page de secours affichée par le Service Worker hors connexion."""
    return render(request, "offline.html")
