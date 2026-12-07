"""Routes de l'app chat (API conversations, messages, recherche, groupes + page HTML groupes)."""

from django.urls import path

from chat.views.conversation import (
    ConversationDetailAPIView,
    ConversationDraftAPIView,
    ConversationListCreateAPIView,
    ConversationMuteAPIView,
    ConversationOrganizationAPIView,
    MessageSearchAPIView,
    SavedMessagesAPIView,
)
from chat.views.group import (
    GroupInviteCreateAPIView,
    GroupInviteJoinAPIView,
    GroupJoinPageView,
    GroupListCreateAPIView,
    GroupListPageView,
    GroupMemberAddAPIView,
    GroupMemberDetailAPIView,
    GroupMembersPageView,
    PinMessageAPIView,
)
from chat.views.message import MarkDeliveredAPIView, MarkReadAPIView, MessageListCreateAPIView

app_name = "chat"

urlpatterns = [
    path("conversations/", ConversationListCreateAPIView.as_view(), name="conversation-list"),
    path("conversations/<uuid:conversation_id>/", ConversationDetailAPIView.as_view(), name="conversation-detail"),
    path("conversations/<uuid:conversation_id>/mute/", ConversationMuteAPIView.as_view(), name="conversation-mute"),
    path("conversations/<uuid:conversation_id>/draft/", ConversationDraftAPIView.as_view(), name="conversation-draft"),
    path("conversations/<uuid:conversation_id>/organize/", ConversationOrganizationAPIView.as_view(), name="conversation-organize"),
    path("saved/", SavedMessagesAPIView.as_view(), name="saved-messages"),
    path("conversations/<uuid:conversation_id>/messages/", MessageListCreateAPIView.as_view(), name="message-list"),
    path("conversations/<uuid:conversation_id>/read/", MarkReadAPIView.as_view(), name="message-read"),
    path("conversations/<uuid:conversation_id>/delivered/", MarkDeliveredAPIView.as_view(), name="message-delivered"),
    path("conversations/<uuid:conversation_id>/pin/", PinMessageAPIView.as_view(), name="message-pin"),
    path("search/", MessageSearchAPIView.as_view(), name="message-search"),
    path("groups/", GroupListCreateAPIView.as_view(), name="group-api-list"),
    path("groups/<uuid:conversation_id>/members/", GroupMemberAddAPIView.as_view(), name="group-member-add"),
    path("groups/<uuid:conversation_id>/members/<uuid:user_id>/", GroupMemberDetailAPIView.as_view(), name="group-member-detail"),
    path("groups/<uuid:conversation_id>/invite/", GroupInviteCreateAPIView.as_view(), name="group-invite-create"),
    path("groups/join/<str:token>/", GroupInviteJoinAPIView.as_view(), name="group-invite-join"),
    path("groups/join-page/<str:token>/", GroupJoinPageView.as_view(), name="group-join-page"),
    path("groups/<uuid:conversation_id>/members/page/", GroupMembersPageView.as_view(), name="group-members"),
    path("groups/page/", GroupListPageView.as_view(), name="group-list"),
]
