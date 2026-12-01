"""Vue de santé (/health/) vérifiant PostgreSQL et le cache Redis."""

from django.core.cache import cache
from django.db import connection
from django.http import JsonResponse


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
