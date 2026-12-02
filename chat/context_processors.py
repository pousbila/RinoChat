"""Context processor exposant les compteurs de messages non lus sur toutes les pages."""

from chat.services.conversation import get_unread_counts


def unread_counts(request) -> dict:
    """Injecte unread_chats_count, unread_groups_count et unread_communities_count."""
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return {
            "unread_chats_count": 0,
            "unread_groups_count": 0,
            "unread_communities_count": 0,
        }
    counts = get_unread_counts(user)
    return {
        "unread_chats_count": counts["direct_unread"],
        "unread_groups_count": counts["groups_unread"],
        "unread_communities_count": counts["communities_unread"],
    }
