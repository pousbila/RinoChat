"""Vue HTML principale de l'accueil du chat (1-to-1, actions rapides, mobile-first, statuts)."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.models import User
from chat.models import ConversationParticipant, Message
from chat.services.conversation import (
    get_or_create_direct_conversation,
    get_unread_counts,
    get_user_conversation,
    list_user_conversations,
    mute_conversation,
    suggest_contacts_for_user,
)
from chat.services.group import pin_message, remove_group_member
from chat.services.message import list_messages, mark_messages_read, send_message
from chat.services.search import search_messages
from core.enums import ConversationType, ParticipantRole
from core.exceptions import DomainError
from moderation.services.blocking import block_user
from statuses.services.status import list_visible_statuses

PIN_ROLES = {ParticipantRole.ADMIN, ParticipantRole.OWNER, ParticipantRole.MODERATOR}


def _decorate_conversation(conv, current_user):
    """Ajoute titre, initiales, avatar, interlocuteur et statut en ligne pour le template."""
    other = None
    if conv.type == ConversationType.DIRECT:
        other = conv.direct_user_high if conv.direct_user_low_id == current_user.pk else conv.direct_user_low
        title = other.display_name if other else "Conversation"
        initials = other.initials if other else "?"
        avatar_url = other.avatar_url if other else None
        is_online = bool(other and other.is_online)
    else:
        title = conv.name or "Groupe"
        parts = [p for p in title.split() if p]
        initials = (f"{parts[0][0]}{parts[-1][0]}" if len(parts) >= 2 else title[:1]).upper()
        avatar_url = conv.avatar_url
        is_online = False
    last_msg = conv.messages.select_related("sender").order_by("-created_at").first()
    community_id = None
    if conv.type == ConversationType.COMMUNITY:
        comm = getattr(conv, "community", None)
        community_id = comm.id if comm else None
    return {
        "obj": conv,
        "id": conv.id,
        "type": conv.type,
        "title": title,
        "initials": initials,
        "avatar_url": avatar_url,
        "is_online": is_online,
        "other_user": other,
        "community_id": community_id,
        "last_message": last_msg,
    }


@login_required
def chat_home(request):
    """Affiche les conversations 1-to-1, gère création, envoi, sourdine, blocage et épinglage."""
    if request.method == "POST":
        action = request.POST.get("action")
        conv_id = request.POST.get("conversation_id", "").strip()

        if action == "start_direct":
            recipient_id = request.POST.get("recipient_id", "").strip()
            recipient_email = request.POST.get("recipient_email", "").strip()
            target = None
            if recipient_id:
                target = User.objects.filter(pk=recipient_id, is_active=True).first()
            elif recipient_email:
                target = User.objects.filter(email__iexact=recipient_email, is_active=True).first()
            if target is None:
                messages.error(request, "Aucun utilisateur actif trouvé avec cette adresse email.")
                return redirect("chat-home")
            try:
                conv = get_or_create_direct_conversation(request.user, target)
                return redirect(f"/chat/?c={conv.id}")
            except DomainError as exc:
                messages.error(request, exc.message)
                return redirect("chat-home")

        elif action == "send_message" and conv_id:
            try:
                conv = get_user_conversation(request.user, conv_id)
                send_message(
                    conv,
                    request.user,
                    content=request.POST.get("content", ""),
                    attachment=request.FILES.get("attachment"),
                )
                return redirect(f"/chat/?c={conv.id}")
            except DomainError as exc:
                messages.error(request, exc.message)
                return redirect(f"/chat/?c={conv_id}")

        elif action == "mute" and conv_id:
            duration = request.POST.get("duration", "8h")
            try:
                conv = get_user_conversation(request.user, conv_id)
                mute_conversation(request.user, conv, duration)
                if duration == "off":
                    messages.success(request, "Notifications réactivées pour cette conversation.")
                else:
                    messages.success(request, "Conversation mise en sourdine.")
            except DomainError as exc:
                messages.error(request, exc.message)
            return redirect(f"/chat/?c={conv_id}")

        elif action == "block_peer" and conv_id:
            try:
                conv = get_user_conversation(request.user, conv_id)
                if conv.type == ConversationType.DIRECT:
                    other = conv.direct_user_high if conv.direct_user_low_id == request.user.pk else conv.direct_user_low
                    if other:
                        block_user(request.user, other)
                        messages.success(request, f"{other.display_name} a été bloqué.")
            except DomainError as exc:
                messages.error(request, exc.message)
            return redirect("chat-home")

        elif action == "pin_message" and conv_id:
            message_id = request.POST.get("message_id", "").strip()
            try:
                conv = get_user_conversation(request.user, conv_id)
                msg = get_object_or_404(Message, pk=message_id, conversation=conv) if message_id else None
                pin_message(conv, request.user, msg)
                messages.success(request, "Message épinglé." if msg else "Message désépinglé.")
            except DomainError as exc:
                messages.error(request, exc.message)
            return redirect(f"/chat/?c={conv_id}")

        elif action == "leave_group" and conv_id:
            try:
                conv = get_user_conversation(request.user, conv_id)
                remove_group_member(conv, request.user, request.user)
                messages.success(request, f"Vous avez quitté « {conv.name} ».")
                return redirect("chat:group-list")
            except DomainError as exc:
                messages.error(request, exc.message)
                return redirect(f"/chat/?c={conv_id}")

    query = request.GET.get("q", "").strip()
    search_results = list(search_messages(request.user, query)[:30]) if query else []

    convs = list(list_user_conversations(request.user, conv_type=ConversationType.DIRECT))

    active_id = request.GET.get("c", "").strip()
    mobile_chat_open = bool(active_id)
    active_obj = None
    active_messages = []
    if active_id:
        try:
            active_obj = get_user_conversation(request.user, active_id)
            mark_messages_read(active_obj, request.user)
            active_messages = list(list_messages(active_obj, request.user)[:50])[::-1]
        except DomainError:
            active_obj = None
            mobile_chat_open = False
    elif convs:
        active_obj = convs[0]
        mark_messages_read(active_obj, request.user)
        active_messages = list(list_messages(active_obj, request.user)[:50])[::-1]

    unread_map = get_unread_counts(request.user)["per_conversation"]
    decorated_convs = []
    for c in convs:
        item = _decorate_conversation(c, request.user)
        item["unread_count"] = unread_map.get(c.id, 0)
        decorated_convs.append(item)

    active_conv = _decorate_conversation(active_obj, request.user) if active_obj else None
    active_is_muted = False
    can_pin_active = False
    if active_conv:
        active_conv["unread_count"] = 0
        part = ConversationParticipant.objects.filter(
            conversation=active_obj, user=request.user, left_at__isnull=True
        ).first()
        if part:
            active_is_muted = bool(part.muted_until and part.muted_until > timezone.now())
            can_pin_active = part.role in PIN_ROLES

    suggested_contacts = suggest_contacts_for_user(request.user, limit=12)
    active_statuses = list(list_visible_statuses(request.user)[:12])

    return render(
        request,
        "chat/home.html",
        {
            "user": request.user,
            "conversations": decorated_convs,
            "active_conversation": active_conv,
            "active_is_muted": active_is_muted,
            "can_pin_active": can_pin_active,
            "mobile_chat_open": mobile_chat_open,
            "chat_messages": active_messages,
            "suggested_contacts": suggested_contacts,
            "search_query": query,
            "search_results": search_results,
            "active_statuses": active_statuses,
        },
    )
