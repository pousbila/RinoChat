"""Services métier des appels WebRTC audio, vidéo et salons vocaux Huddles (V2.2)."""

from django.db import transaction
from django.utils import timezone

from accounts.models import User
from accounts.services.privacy import can_call_user
from chat.models import CallSession, Conversation, ConversationParticipant
from core.enums import CallStatus, CallType, ConversationType
from core.exceptions import DomainError, PermissionDeniedError


@transaction.atomic
def start_call(user: User, conversation_id, *, call_type: str = CallType.AUDIO) -> CallSession:
    """Initie un appel audio, vidéo ou salon vocal Huddle dans une conversation autorisée."""
    if call_type not in CallType.values:
        raise DomainError("Type d'appel invalide (audio, video ou huddle).")

    part = ConversationParticipant.objects.filter(
        conversation_id=conversation_id,
        user=user,
        left_at__isnull=True,
    ).select_related("conversation", "conversation__direct_user_low", "conversation__direct_user_high").first()
    if part is None:
        raise PermissionDeniedError("Vous devez être membre de la conversation pour lancer un appel.")

    conv = part.conversation
    if conv.type == ConversationType.SAVED:
        raise DomainError("Impossible de lancer un appel dans Messages enregistrés.")
    if conv.type == ConversationType.DIRECT:
        other = conv.direct_user_high if conv.direct_user_low_id == user.pk else conv.direct_user_low
        if other and not can_call_user(user, other):
            raise PermissionDeniedError("Cet utilisateur n'autorise pas les appels de votre part.")

    session = CallSession.objects.create(
        conversation=conv,
        initiator=user,
        call_type=call_type,
        status=CallStatus.ONGOING if call_type == CallType.HUDDLE else CallStatus.RINGING,
    )
    session.participants.add(user)
    return session


@transaction.atomic
def join_call(user: User, call_id) -> CallSession:
    """Rejoint un appel WebRTC ou un salon vocal en cours (max 16 participants)."""
    session = CallSession.objects.select_related("conversation").filter(pk=call_id).first()
    if session is None:
        raise DomainError("Appel introuvable.")
    is_member = ConversationParticipant.objects.filter(
        conversation=session.conversation, user=user, left_at__isnull=True
    ).exists()
    if not is_member:
        raise PermissionDeniedError("Accès refusé à cet appel.")
    if session.status in (CallStatus.ENDED, CallStatus.MISSED, CallStatus.DECLINED):
        raise DomainError("Cet appel est déjà terminé.")
    if session.participants.count() >= 16 and not session.participants.filter(pk=user.pk).exists():
        raise DomainError("Limite de 16 participants atteinte pour cet appel.")

    session.participants.add(user)
    if session.status == CallStatus.RINGING:
        session.status = CallStatus.ONGOING
        session.save(update_fields=["status"])
    return session


@transaction.atomic
def end_call(user: User, call_id, *, status: str = CallStatus.ENDED) -> CallSession:
    """Termine un appel (ou le marque manqué / refusé)."""
    session = CallSession.objects.select_related("conversation").filter(pk=call_id).first()
    if session is None:
        raise DomainError("Appel introuvable.")
    is_member = ConversationParticipant.objects.filter(
        conversation=session.conversation, user=user, left_at__isnull=True
    ).exists()
    if not is_member:
        raise PermissionDeniedError("Accès refusé à cet appel.")
    if status not in (CallStatus.ENDED, CallStatus.MISSED, CallStatus.DECLINED):
        status = CallStatus.ENDED

    session.status = status
    session.ended_at = timezone.now()
    session.save(update_fields=["status", "ended_at"])
    return session


def list_user_calls(user: User):
    """Retourne l'historique des appels (entrants, sortants, manqués, salons vocaux) de l'utilisateur."""
    conv_ids = Conversation.objects.for_user(user).values_list("id", flat=True)
    return (
        CallSession.objects.filter(conversation_id__in=conv_ids)
        .select_related("conversation", "initiator")
        .prefetch_related("participants")
        .order_by("-started_at")[:50]
    )
