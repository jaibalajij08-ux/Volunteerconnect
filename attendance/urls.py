"""URL routes for volunteer attendance monitoring and updates."""

from django.urls import path

from . import views

app_name = 'attendance'

urlpatterns = [
    path('', views.attendance_list_view, name='attendance_list'),
    path('mark/<int:attendance_id>/', views.mark_attendance_view, name='mark_attendance'),
]
