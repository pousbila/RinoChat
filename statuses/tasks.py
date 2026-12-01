"""Tâches Celery planifiées de l'app statuses (PRD §4.7)."""

import logging

from celery import shared_task

from statuses.services.status import anonymize_old_status_views, delete_expired_statuses

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=3,
    soft_time_limit=120,
    time_limit=180,
)
def expire_statuses(self) -> int:
    """Supprime toutes les heures les statuts expirés (> 24h) et leurs médias."""
    count = delete_expired_statuses()
    logger.info("expire_statuses terminé : %s statuts supprimés", count)
    return count


@shared_task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=3,
    soft_time_limit=120,
    time_limit=180,
)
def cleanup_status_views(self) -> int:
    """Anonymise quotidiennement les vues de statuts âgées de plus de 7 jours."""
    count = anonymize_old_status_views(days=7)
    logger.info("cleanup_status_views terminé : %s vues anonymisées", count)
    return count
