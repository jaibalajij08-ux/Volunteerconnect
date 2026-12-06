"""Django admin configuration for attendance app."""

from django.contrib import admin

from .models import Attendance


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ('volunteer', 'shift', 'status', 'marked_by', 'marked_at')
    list_filter = ('status', 'shift__date')
    search_fields = ('volunteer__username', 'shift__title')
