"""Admin Django pour l'app chat."""

from django.contrib import admin

from chat.models import Conversation, ConversationParticipant, Message


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("id", "type", "name", "created_by", "updated_at")
    list_filter = ("type",)
    search_fields = ("name",)


@admin.register(ConversationParticipant)
class ConversationParticipantAdmin(admin.ModelAdmin):
    list_display = ("conversation", "user", "role", "joined_at", "left_at")
    list_filter = ("role",)


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("id", "conversation", "sender", "status", "created_at")
    list_filter = ("status",)
