"""Commande d'initialisation automatique des tâches périodiques Celery Beat (V2.3)."""

from django.core.management.base import BaseCommand
from django_celery_beat.models import IntervalSchedule, PeriodicTask


class Command(BaseCommand):
    help = "Enregistre les tâches périodiques Celery Beat (statuts, RGPD, messages éphémères/programmés, rappels)."

    def handle(self, *args, **options):
        every_minute, _ = IntervalSchedule.objects.get_or_create(every=1, period=IntervalSchedule.MINUTES)
        every_hour, _ = IntervalSchedule.objects.get_or_create(every=1, period=IntervalSchedule.HOURS)
        every_day, _ = IntervalSchedule.objects.get_or_create(every=1, period=IntervalSchedule.DAYS)

        tasks = [
            ("Dispatch scheduled messages", "chat.dispatch_scheduled_messages", every_minute),
            ("Process message reminders", "chat.process_due_reminders", every_minute),
            ("Purge expired disappearing messages", "chat.purge_expired_messages", every_hour),
            ("Delete expired statuses", "statuses.tasks.delete_expired_statuses_task", every_hour),
            ("Anonymize old status views", "statuses.tasks.anonymize_old_status_views_task", every_day),
            ("Purge scheduled account deletions", "accounts.tasks.purge_scheduled_deletions_task", every_day),
        ]
        for name, task_path, schedule in tasks:
            PeriodicTask.objects.update_or_create(
                name=name,
                defaults={"task": task_path, "interval": schedule, "enabled": True},
            )
        self.stdout.write(self.style.SUCCESS(f"{len(tasks)} tâches périodiques Celery Beat synchronisées."))
