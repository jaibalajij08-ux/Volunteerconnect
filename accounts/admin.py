"""Django admin configuration for accounts app."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import AuditLog, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ('username', 'email', 'first_name', 'last_name', 'role', 'is_active')
    list_filter = ('role', 'is_active', 'is_staff')
    fieldsets = BaseUserAdmin.fieldsets + (
        ('VolunteerConnect Role & Profile', {'fields': ('role', 'phone', 'skills')}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ('VolunteerConnect Role & Profile', {'fields': ('role', 'phone', 'skills')}),
    )


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('timestamp', 'actor_username', 'action_type', 'target_model', 'target_id', 'result')
    list_filter = ('result', 'action_type', 'target_model')
    search_fields = ('actor_username', 'action_type', 'target_id', 'details')
    readonly_fields = (
        'actor',
        'actor_username',
        'action_type',
        'target_model',
        'target_id',
        'old_state',
        'new_state',
        'result',
        'details',
        'timestamp',
    )
