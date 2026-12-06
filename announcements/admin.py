"""Django admin configuration for announcements app."""

from django.contrib import admin

from .models import Announcement


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ('title', 'priority', 'event', 'zone', 'created_by', 'is_active', 'created_at')
    list_filter = ('priority', 'is_active')
    search_fields = ('title', 'message')
