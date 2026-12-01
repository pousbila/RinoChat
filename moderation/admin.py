"""Admin Django pour l'app moderation."""

from django.contrib import admin

from moderation.models import BlockedUser


@admin.register(BlockedUser)
class BlockedUserAdmin(admin.ModelAdmin):
    list_display = ("blocker", "blocked", "created_at")
    search_fields = ("blocker__email", "blocked__email")
