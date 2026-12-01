"""Service de recherche full-text dans les messages accessibles à l'utilisateur."""

from django.db import connection
from django.db.models import QuerySet

from accounts.models import User
from chat.models import Conversation, Message


def search_messages(user: User, query: str) -> QuerySet[Message]:
    """Recherche les messages des conversations actives de `user` (anti-IDOR)."""
    cleaned = (query or "").strip()
    if not cleaned:
        return Message.objects.none()

    user_convs = Conversation.objects.for_user(user)
    base_qs = Message.objects.filter(conversation__in=user_convs).select_related("sender", "conversation")

    if connection.vendor == "postgresql":
        from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector

        vector = SearchVector("content", config="french")
        sq = SearchQuery(cleaned, config="french")
        return (
            base_qs.annotate(search=vector, rank=SearchRank(vector, sq))
            .filter(search=sq)
            .order_by("-rank", "-created_at")
        )

    return base_qs.filter(content__icontains=cleaned).order_by("-created_at")
