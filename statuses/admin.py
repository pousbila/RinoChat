"""Admin Django pour l'app statuses."""

from django.contrib import admin

from statuses.models import Status, StatusExclusion, StatusView


@admin.register(Status)
class StatusAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "type", "expires_at", "created_at")
    list_filter = ("type",)


@admin.register(StatusView)
class StatusViewAdmin(admin.ModelAdmin):
    list_display = ("status", "viewer", "viewed_at")


@admin.register(StatusExclusion)
class StatusExclusionAdmin(admin.ModelAdmin):
    list_display = ("user", "excluded_user", "created_at")
