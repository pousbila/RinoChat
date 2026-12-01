"""Middleware mettant à jour last_seen_at / is_online avec throttling cache."""

import logging

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone
from django.utils.deprecation import MiddlewareMixin

logger = logging.getLogger(__name__)
LAST_SEEN_THROTTLE_SECONDS = 60


class LastSeenMiddleware(MiddlewareMixin):
    """Met à jour last_seen_at au plus une fois par minute par utilisateur."""

    def process_request(self, request):
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated:
            return None

        cache_key = f"last_seen:{user.pk}"
        try:
            already_recent = cache.get(cache_key)
        except Exception:
            already_recent = False

        if already_recent:
            return None

        now = timezone.now()
        get_user_model().objects.filter(pk=user.pk).update(last_seen_at=now, is_online=True)
        user.last_seen_at = now
        user.is_online = True
        try:
            cache.set(cache_key, True, timeout=LAST_SEEN_THROTTLE_SECONDS)
        except Exception:
            logger.debug("Cache indisponible pour last_seen (user_id=%s)", user.pk)
        return None
