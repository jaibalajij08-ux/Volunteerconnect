"""Django admin configuration for events app."""

from django.contrib import admin

from .models import Event, Shift, Zone


@admin.register(Zone)
class ZoneAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'location_area', 'lead', 'created_at')
    search_fields = ('name', 'code', 'location_area')


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ('title', 'zone', 'location', 'start_date', 'end_date', 'status', 'created_by')
    list_filter = ('status', 'zone', 'start_date')
    search_fields = ('title', 'location', 'description')


@admin.register(Shift)
class ShiftAdmin(admin.ModelAdmin):
    list_display = ('title', 'event', 'zone', 'date', 'start_time', 'end_time', 'capacity', 'status')
    list_filter = ('status', 'zone', 'date')
    search_fields = ('title', 'event__title')
