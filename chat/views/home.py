"""Vue HTML principale de l'accueil du chat (conversations réelles, envoi, recherche, statuts)."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from accounts.models import User
from chat.services.conversation import (
    get_or_create_direct_conversation,
    get_unread_counts,
    get_user_conversation,
    list_user_conversations,
    suggest_contacts_for_user,
)
from chat.services.message import list_messages, mark_messages_read, send_message
from chat.services.search import search_messages
from core.enums import ConversationType
from core.exceptions import DomainError
from statuses.services.status import list_visible_statuses


def _decorate_conversation(conv, current_user):
    """Ajoute titre, initiales, avatar et statut en ligne pour le template."""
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
    return {
        "obj": conv,
        "id": conv.id,
        "type": conv.type,
        "title": title,
        "initials": initials,
        "avatar_url": avatar_url,
        "is_online": is_online,
        "last_message": last_msg,
    }


@login_required
def chat_home(request):
    """Affiche les vraies conversations, gère la création 1-to-1, l'envoi et la recherche."""
    if request.method == "POST":
        action = request.POST.get("action")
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
        elif action == "send_message":
            conv_id = request.POST.get("conversation_id")
            if conv_id:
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

    query = request.GET.get("q", "").strip()
    search_results = list(search_messages(request.user, query)[:30]) if query else []

    convs = list(list_user_conversations(request.user, conv_type=ConversationType.DIRECT))

    active_id = request.GET.get("c")
    active_obj = None
    active_messages = []
    if active_id:
        try:
            active_obj = get_user_conversation(request.user, active_id)
            mark_messages_read(active_obj, request.user)
            active_messages = list(list_messages(active_obj, request.user)[:50])[::-1]
        except DomainError:
            active_obj = None
    elif convs:
        active_obj = convs[0]
        mark_messages_read(active_obj, request.user)
        active_messages = list(list_messages(active_obj, request.user)[:50])[::-1]

    # Calcul des non-lus APRÈS avoir marqué la conversation ouverte comme lue
    unread_map = get_unread_counts(request.user)["per_conversation"]
    decorated_convs = []
    for c in convs:
        item = _decorate_conversation(c, request.user)
        item["unread_count"] = unread_map.get(c.id, 0)
        decorated_convs.append(item)

    active_conv = _decorate_conversation(active_obj, request.user) if active_obj else None
    if active_conv:
        active_conv["unread_count"] = 0

    suggested_contacts = suggest_contacts_for_user(request.user, limit=12)
    active_statuses = list(list_visible_statuses(request.user)[:12])

    return render(
        request,
        "chat/home.html",
        {
            "user": request.user,
            "conversations": decorated_convs,
            "active_conversation": active_conv,
            "chat_messages": active_messages,
            "suggested_contacts": suggested_contacts,
            "search_query": query,
            "search_results": search_results,
            "active_statuses": active_statuses,
        },
    )
