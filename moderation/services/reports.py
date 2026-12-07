"""Services métier de signalement (Report) et journal d'audit de modération (V2.2)."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from core.enums import CommunityRole, PlatformRole, ReportReason, ReportStatus
from moderation.models import ModerationAuditLog, Report


def log_moderation_action(actor: User | None, action: str, target_type: str, target_id, details: str = "") -> ModerationAuditLog:
    """Enregistre une entrée immuable dans le journal d'audit de modération."""
    return ModerationAuditLog.objects.create(
        actor=actor,
        action=action[:64],
        target_type=target_type[:32],
        target_id=str(target_id)[:64],
        details=(details or "")[:500],
    )


@transaction.atomic
def create_report(
    reporter: User,
    *,
    reason: str = ReportReason.OTHER,
    details: str = "",
    reported_user: User | None = None,
    reported_message=None,
    community=None,
) -> Report:
    """Crée un signalement (utilisateur, message ou communauté)."""
    if not reported_user and not reported_message:
        raise ValidationError({"target": "Vous devez cibler un utilisateur ou un message à signaler."})
    if reported_user and reported_user.pk == reporter.pk:
        raise ValidationError({"reported_user": "Vous ne pouvez pas vous signaler vous-même."})
    if reason not in ReportReason.values:
        raise ValidationError({"reason": "Motif de signalement invalide."})

    if reported_message and not reported_user:
        reported_user = reported_message.sender

    report = Report.objects.create(
        reporter=reporter,
        reported_user=reported_user,
        reported_message=reported_message,
        community=community,
        reason=reason,
        details=(details or "").strip()[:500],
    )
    return report


def _is_moderator_for_report(actor: User, report: Report) -> bool:
    if actor.is_staff or actor.is_superuser or actor.platform_role in (PlatformRole.PLATFORM_MODERATOR, PlatformRole.SUPPORT):
        return True
    if report.community_id:
        from communities.models import CommunityMember

        return CommunityMember.objects.filter(
            community_id=report.community_id,
            user=actor,
            role__in=[CommunityRole.OWNER, CommunityRole.MODERATOR],
        ).exists()
    return False


def list_reports_for_moderator(actor: User):
    """Liste les signalements visibles par un modérateur plateforme ou modérateur de communauté."""
    qs = Report.objects.select_related("reporter", "reported_user", "reported_message", "community", "reviewed_by")
    if actor.is_staff or actor.is_superuser or actor.platform_role in (PlatformRole.PLATFORM_MODERATOR, PlatformRole.SUPPORT):
        return qs
    from communities.models import CommunityMember

    mod_comm_ids = CommunityMember.objects.filter(
        user=actor,
        role__in=[CommunityRole.OWNER, CommunityRole.MODERATOR],
    ).values_list("community_id", flat=True)
    return qs.filter(community_id__in=mod_comm_ids)


@transaction.atomic
def resolve_report(actor: User, report_id, *, new_status: str = ReportStatus.RESOLVED, note: str = "") -> Report:
    """Traite un signalement (resolved / dismissed / reviewed) et écrit dans l'audit log."""
    report = Report.objects.select_related("community").filter(id=report_id).first()
    if report is None:
        raise ValidationError({"report": "Signalement introuvable."})
    if not _is_moderator_for_report(actor, report):
        raise PermissionDenied("Action réservée aux modérateurs.")
    if new_status not in ReportStatus.values:
        raise ValidationError({"status": "Statut de signalement invalide."})

    report.status = new_status
    report.reviewed_by = actor
    report.reviewed_at = timezone.now()
    report.save(update_fields=["status", "reviewed_by", "reviewed_at"])
    log_moderation_action(actor, f"report.{new_status}", "report", report.id, details=note)
    return report
