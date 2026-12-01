"""Exceptions de domaine centralisées et handler DRF uniforme (CONVENTIONS.md §9)."""

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler


class DomainError(Exception):
    """Erreur métier générique traduisible en réponse HTTP JSON uniforme."""

    code: str = "domain_error"
    status_code: int = status.HTTP_400_BAD_REQUEST

    def __init__(self, message: str, *, code: str | None = None, details: dict | None = None, status_code: int | None = None):
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code
        self.details = details or {}


class PermissionDeniedError(DomainError):
    code = "permission_denied"
    status_code = status.HTTP_403_FORBIDDEN


class BlockedUserError(DomainError):
    code = "user_blocked"
    status_code = status.HTTP_403_FORBIDDEN


class NotFoundError(DomainError):
    code = "not_found"
    status_code = status.HTTP_404_NOT_FOUND


class ConflictError(DomainError):
    code = "conflict"
    status_code = status.HTTP_409_CONFLICT


def custom_exception_handler(exc, context):
    """Traduit les DomainError en réponses JSON homogènes."""
    if isinstance(exc, DomainError):
        return Response(
            {
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
            },
            status=exc.status_code,
        )
    return drf_exception_handler(exc, context)
