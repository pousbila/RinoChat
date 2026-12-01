"""Tâches Celery de l'app accounts (PRD §4.7)."""

import logging

from celery import shared_task

from accounts.services.account_deletion import finalize_due_account_deletions

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=3,
    soft_time_limit=120,
    time_limit=180,
)
def process_account_deletion(self) -> int:
    """Finalise quotidiennement les suppressions de comptes expirées (> 30 jours)."""
    deleted_count = finalize_due_account_deletions()
    logger.info("process_account_deletion terminé : %s comptes anonymisés", deleted_count)
    return deleted_count
