"""URL routes for community announcements."""

from django.urls import path

from . import views

app_name = 'announcements'

urlpatterns = [
    path('', views.announcement_list_view, name='announcement_list'),
    path('create/', views.announcement_create_view, name='announcement_create'),
    path('<int:announcement_id>/delete/', views.announcement_delete_view, name='announcement_delete'),
]
