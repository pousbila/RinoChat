"""Django admin registration for accounts models."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from accounts.models import User, UserSettings


@admin.register(UserSettings)
class UserSettingsAdmin(admin.ModelAdmin):
    list_display = ("user", "theme", "font_family", "notify_direct", "privacy_last_seen", "updated_at")
    search_fields = ("user__email", "user__display_name")


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Configuration de l'admin Django pour le modèle User custom."""

    list_display = ("email", "display_name", "is_email_verified", "is_staff", "is_superuser", "is_active")
    list_filter = ("is_email_verified", "is_staff", "is_superuser", "is_active")
    search_fields = ("email", "display_name", "username")
    ordering = ("email",)
    fieldsets = BaseUserAdmin.fieldsets + (
        ("Profil RinoChat", {"fields": ("display_name", "avatar_url", "bio", "is_email_verified", "is_online", "last_seen_at")}),
    )
