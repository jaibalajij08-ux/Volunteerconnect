"""URL routes for volunteer shift browsing, registration, and personal schedule."""

from django.urls import path

from . import views

app_name = 'volunteers'

urlpatterns = [
    path('shifts/', views.available_shifts_view, name='available_shifts'),
    path('api/shifts/', views.available_shifts_api, name='available_shifts_api'),
    path('shifts/<int:shift_id>/register/', views.register_shift_view, name='register_shift'),
    path('signups/<int:signup_id>/cancel/', views.cancel_signup_view, name='cancel_signup'),
    path('my-schedule/', views.my_schedule_view, name='my_schedule'),
]
