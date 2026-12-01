"""Admin Django pour l'app communities."""

from django.contrib import admin

from communities.models import Community, CommunityMember


@admin.register(Community)
class CommunityAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "visibility", "owner", "created_at")
    list_filter = ("category", "visibility")
    search_fields = ("name",)


@admin.register(CommunityMember)
class CommunityMemberAdmin(admin.ModelAdmin):
    list_display = ("community", "user", "role", "membership_status", "joined_at")
    list_filter = ("role", "membership_status")
