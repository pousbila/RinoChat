"""Vue HTML principale de l'accueil du chat (V2.0 : confidentialité active, organisation, brouillons, dossiers)."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.models import User
from accounts.services.privacy import can_see_avatar, can_see_online, format_presence_label
from accounts.services.profile import get_user_settings
from chat.models import ConversationParticipant, Message
from chat.services.conversation import (
    get_or_create_direct_conversation,
    get_or_create_saved_messages,
    get_unread_counts,
    get_user_conversation,
    list_user_conversations,
    mute_conversation,
    set_conversation_folder,
    suggest_contacts_for_user,
    toggle_archive_conversation,
    toggle_mark_unread,
    toggle_pin_conversation,
)
from chat.services.group import pin_message, remove_group_member
from chat.services.message import list_messages, mark_messages_read, send_message
from chat.services.search import search_messages
from core.enums import ConversationType, ParticipantRole
from core.exceptions import DomainError
from moderation.services.blocking import block_user
from statuses.services.status import list_visible_statuses

PIN_ROLES = {ParticipantRole.ADMIN, ParticipantRole.OWNER, ParticipantRole.MODERATOR}


def _decorate_conversation(conv, current_user, participant_map=None):
    """Ajoute titre, initiales, avatar (selon confidentialité), présence formatée et métadonnées V2.0."""
    other = None
    presence_label = ""
    if conv.type == ConversationType.SAVED:
        title = "Messages enregistrés"
        initials = "📌"
        avatar_url = None
        is_online = False
        presence_label = "Espace personnel"
    elif conv.type == ConversationType.DIRECT:
        other = conv.direct_user_high if conv.direct_user_low_id == current_user.pk else conv.direct_user_low
        title = other.display_name if other else "Conversation"
        initials = other.initials if other else "?"
        avatar_url = other.avatar_url if (other and can_see_avatar(current_user, other)) else None
        is_online = bool(other and other.is_online and can_see_online(current_user, other))
        presence_label = format_presence_label(current_user, other) if other else ""
        if other and other.status_message and presence_label:
            presence_label = f"{presence_label} · {other.status_message}"
        elif other and other.status_message:
            presence_label = other.status_message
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

    part = participant_map.get(conv.id) if participant_map else None
    return {
        "obj": conv,
        "id": conv.id,
        "type": conv.type,
        "title": title,
        "initials": initials,
        "avatar_url": avatar_url,
        "is_online": is_online,
        "presence_label": presence_label,
        "other_user": other,
        "community_id": community_id,
        "last_message": last_msg,
        "is_pinned": bool(part and part.is_pinned),
        "is_archived": bool(part and part.is_archived),
        "marked_unread": bool(part and part.marked_unread),
        "draft_text": part.draft_text if part else "",
        "folder": part.folder if part else "",
    }


@login_required
def chat_home(request):
    """Affiche les conversations 1-to-1, gère création (@handle/email), organisation et envoi."""
    if request.method == "POST":
        action = request.POST.get("action")
        conv_id = request.POST.get("conversation_id", "").strip()

        if action == "open_saved":
            saved = get_or_create_saved_messages(request.user)
            return redirect(f"/chat/?c={saved.id}")

        if action == "start_direct":
            recipient_id = request.POST.get("recipient_id", "").strip()
            recipient_input = request.POST.get("recipient_email", "").strip()
            target = None
            if recipient_id:
                target = User.objects.filter(pk=recipient_id, is_active=True).first()
            elif recipient_input.startswith("@"):
                target = User.objects.filter(handle__iexact=recipient_input.lstrip("@"), is_active=True).first()
            elif recipient_input:
                target = (
                    User.objects.filter(email__iexact=recipient_input, is_active=True).first()
                    or User.objects.filter(handle__iexact=recipient_input, is_active=True).first()
                )
            if target is None:
                messages.error(request, "Aucun utilisateur actif trouvé avec cet email ou @pseudo.")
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
                    reply_to_id=request.POST.get("reply_to_id") or None,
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
                messages.success(
                    request,
                    "Notifications réactivées." if duration == "off" else "Conversation mise en sourdine.",
                )
            except DomainError as exc:
                messages.error(request, exc.message)
            return redirect(f"/chat/?c={conv_id}")

        elif action == "pin_chat" and conv_id:
            try:
                conv = get_user_conversation(request.user, conv_id)
                p = toggle_pin_conversation(request.user, conv)
                messages.success(request, "Conversation épinglée." if p.is_pinned else "Conversation désépinglée.")
            except DomainError as exc:
                messages.error(request, exc.message)
            return redirect(f"/chat/?c={conv_id}")

        elif action == "archive_chat" and conv_id:
            try:
                conv = get_user_conversation(request.user, conv_id)
                p = toggle_archive_conversation(request.user, conv)
                messages.success(request, "Conversation archivée." if p.is_archived else "Conversation désarchivée.")
            except DomainError as exc:
                messages.error(request, exc.message)
            return redirect("chat-home")

        elif action == "mark_unread" and conv_id:
            try:
                conv = get_user_conversation(request.user, conv_id)
                toggle_mark_unread(request.user, conv, unread=True)
                messages.success(request, "Conversation marquée comme non lue.")
            except DomainError as exc:
                messages.error(request, exc.message)
            return redirect("chat-home")

        elif action == "set_folder" and conv_id:
            folder_name = request.POST.get("folder", "")
            try:
                conv = get_user_conversation(request.user, conv_id)
                p = set_conversation_folder(request.user, conv, folder_name)
                messages.success(
                    request,
                    f"Ajouté au dossier « {p.folder} »." if p.folder else "Retiré du dossier.",
                )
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
    active_tab = request.GET.get("tab", "all")
    active_folder = request.GET.get("folder", "").strip()
    search_results = list(search_messages(request.user, query)[:30]) if query else []

    show_archived = active_tab == "archived"
    convs = list(
        list_user_conversations(
            request.user,
            conv_type=ConversationType.DIRECT,
            archived=show_archived,
            folder=active_folder or None,
        )
    )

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

    # Map des métadonnées participant pour l'utilisateur courant
    all_my_parts = list(
        ConversationParticipant.objects.filter(user=request.user, left_at__isnull=True)
    )
    participant_map = {p.conversation_id: p for p in all_my_parts}
    folders = sorted({p.folder for p in all_my_parts if p.folder})

    unread_map = get_unread_counts(request.user)["per_conversation"]
    decorated_convs = []
    for c in convs:
        item = _decorate_conversation(c, request.user, participant_map)
        item["unread_count"] = unread_map.get(c.id, 0)
        if active_tab == "unread" and item["unread_count"] == 0:
            continue
        decorated_convs.append(item)

    active_conv = _decorate_conversation(active_obj, request.user, participant_map) if active_obj else None
    active_is_muted = False
    can_pin_active = False
    if active_conv:
        active_conv["unread_count"] = 0
        part = participant_map.get(active_obj.id)
        if part:
            active_is_muted = bool(part.muted_until and part.muted_until > timezone.now())
            can_pin_active = part.role in PIN_ROLES

    user_settings = get_user_settings(request.user)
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
            "active_tab": active_tab,
            "active_folder": active_folder,
            "folders": folders,
            "chat_messages": active_messages,
            "suggested_contacts": suggested_contacts,
            "search_query": query,
            "search_results": search_results,
            "active_statuses": active_statuses,
            "notify_sound": user_settings.notify_sound,
            "enter_to_send": user_settings.enter_to_send,
        },
    )
