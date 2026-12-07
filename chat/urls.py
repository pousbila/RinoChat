"""Routes de l'app chat (API V1 + V2 conversations, messages, interactions, sondages, galerie, appels, groupes)."""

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
from chat.views.interactions import (
    AdvancedSearchAPIView,
    CallActionAPIView,
    CallListCreateAPIView,
    ConversationGalleryAPIView,
    ConversationPollsAPIView,
    ConversationSettingsV2APIView,
    MessageEditDeleteAPIView,
    MessageForwardAPIView,
    MessageReactionAPIView,
    MessageReminderAPIView,
    MessageStarAPIView,
    PollVoteAPIView,
    StarredMessagesListAPIView,
    ViewOnceOpenAPIView,
)
from chat.views.message import MarkDeliveredAPIView, MarkReadAPIView, MessageListCreateAPIView

app_name = "chat"

urlpatterns = [
    path("conversations/", ConversationListCreateAPIView.as_view(), name="conversation-list"),
    path("conversations/<uuid:conversation_id>/", ConversationDetailAPIView.as_view(), name="conversation-detail"),
    path("conversations/<uuid:conversation_id>/mute/", ConversationMuteAPIView.as_view(), name="conversation-mute"),
    path("conversations/<uuid:conversation_id>/draft/", ConversationDraftAPIView.as_view(), name="conversation-draft"),
    path("conversations/<uuid:conversation_id>/organize/", ConversationOrganizationAPIView.as_view(), name="conversation-organize"),
    path("conversations/<uuid:conversation_id>/v2-settings/", ConversationSettingsV2APIView.as_view(), name="conversation-v2-settings"),
    path("conversations/<uuid:conversation_id>/gallery/", ConversationGalleryAPIView.as_view(), name="conversation-gallery"),
    path("conversations/<uuid:conversation_id>/polls/", ConversationPollsAPIView.as_view(), name="conversation-polls"),
    path("polls/<uuid:poll_id>/vote/", PollVoteAPIView.as_view(), name="poll-vote"),
    path("saved/", SavedMessagesAPIView.as_view(), name="saved-messages"),
    path("starred/", StarredMessagesListAPIView.as_view(), name="starred-messages"),
    path("conversations/<uuid:conversation_id>/messages/", MessageListCreateAPIView.as_view(), name="message-list"),
    path("conversations/<uuid:conversation_id>/read/", MarkReadAPIView.as_view(), name="message-read"),
    path("conversations/<uuid:conversation_id>/delivered/", MarkDeliveredAPIView.as_view(), name="message-delivered"),
    path("conversations/<uuid:conversation_id>/pin/", PinMessageAPIView.as_view(), name="message-pin"),
    path("messages/<uuid:message_id>/", MessageEditDeleteAPIView.as_view(), name="message-edit-delete"),
    path("messages/<uuid:message_id>/react/", MessageReactionAPIView.as_view(), name="message-react"),
    path("messages/<uuid:message_id>/forward/", MessageForwardAPIView.as_view(), name="message-forward"),
    path("messages/<uuid:message_id>/star/", MessageStarAPIView.as_view(), name="message-star"),
    path("messages/<uuid:message_id>/remind/", MessageReminderAPIView.as_view(), name="message-remind"),
    path("messages/<uuid:message_id>/view-once/", ViewOnceOpenAPIView.as_view(), name="message-view-once"),
    path("search/", MessageSearchAPIView.as_view(), name="message-search"),
    path("search/advanced/", AdvancedSearchAPIView.as_view(), name="message-search-advanced"),
    path("calls/", CallListCreateAPIView.as_view(), name="call-list"),
    path("calls/<uuid:call_id>/action/", CallActionAPIView.as_view(), name="call-action"),
    path("groups/", GroupListCreateAPIView.as_view(), name="group-api-list"),
    path("groups/<uuid:conversation_id>/members/", GroupMemberAddAPIView.as_view(), name="group-member-add"),
    path("groups/<uuid:conversation_id>/members/<uuid:user_id>/", GroupMemberDetailAPIView.as_view(), name="group-member-detail"),
    path("groups/<uuid:conversation_id>/invite/", GroupInviteCreateAPIView.as_view(), name="group-invite-create"),
    path("groups/join/<str:token>/", GroupInviteJoinAPIView.as_view(), name="group-invite-join"),
    path("groups/join-page/<str:token>/", GroupJoinPageView.as_view(), name="group-join-page"),
    path("groups/<uuid:conversation_id>/members/page/", GroupMembersPageView.as_view(), name="group-members"),
    path("groups/page/", GroupListPageView.as_view(), name="group-list"),
]
