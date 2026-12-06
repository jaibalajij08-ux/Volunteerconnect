"""Django admin configuration for volunteers app."""

from django.contrib import admin

from .models import Signup


@admin.register(Signup)
class SignupAdmin(admin.ModelAdmin):
    list_display = ('volunteer', 'shift', 'status', 'registered_at', 'cancelled_at')
    list_filter = ('status', 'shift__date')
    search_fields = ('volunteer__username', 'shift__title')
