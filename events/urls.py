"""URL routes for zones, events, and shift management."""

from django.urls import path

from . import views

app_name = 'events'

urlpatterns = [
    path('', views.event_list_view, name='event_list'),
    path('create/', views.event_create_view, name='event_create'),
    path('<int:event_id>/', views.event_detail_view, name='event_detail'),
    path('<int:event_id>/edit/', views.event_edit_view, name='event_edit'),
    path('<int:event_id>/delete/', views.event_delete_view, name='event_delete'),
    path('zones/', views.zone_list_view, name='zone_list'),
    path('zones/create/', views.zone_create_view, name='zone_create'),
    path('zones/<int:zone_id>/edit/', views.zone_edit_view, name='zone_edit'),
    path('zones/<int:zone_id>/delete/', views.zone_delete_view, name='zone_delete'),
    path('shifts/manage/', views.shift_manage_view, name='shift_manage'),
    path('shifts/create/', views.shift_create_view, name='shift_create'),
    path('shifts/<int:shift_id>/edit/', views.shift_edit_view, name='shift_edit'),
    path('shifts/<int:shift_id>/delete/', views.shift_delete_view, name='shift_delete'),
    path('shifts/<int:shift_id>/volunteers/', views.shift_volunteers_view, name='shift_volunteers'),
]
