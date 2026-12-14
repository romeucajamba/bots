from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import MemberProfile, User

admin.site.register(User, UserAdmin)


@admin.register(MemberProfile)
class MemberProfileAdmin(admin.ModelAdmin):
    list_display = ("display_name", "role", "discord_user_id", "is_active")
    list_filter = ("role", "is_active")
    search_fields = ("display_name", "user__username")
