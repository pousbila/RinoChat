"""Classes de pagination DRF (curseur pour flux volumineux, page pour listes)."""

from rest_framework.pagination import CursorPagination, PageNumberPagination


class MessageCursorPagination(CursorPagination):
    """Pagination par curseur sur l'historique des messages (PRD §2.2 : 50/page)."""

    page_size = 50
    page_size_query_param = "page_size"
    max_page_size = 100
    ordering = "-created_at"


class StandardPagePagination(PageNumberPagination):
    """Pagination classique pour les listes (communautés, groupes, utilisateurs bloqués)."""

    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100
