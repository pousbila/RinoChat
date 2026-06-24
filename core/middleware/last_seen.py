"""Middleware updating user last_seen_at on each request."""

from django.utils.deprecation import MiddlewareMixin


class LastSeenMiddleware(MiddlewareMixin):
    """Update the authenticated user last_seen_at timestamp."""

    def process_request(self, request):
        """Process incoming request — implementation pending."""
        return None
