"""Root URL configuration for VolunteerConnect – Live Shift Planner."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('accounts.urls')),
    path('events/', include('events.urls')),
    path('volunteers/', include('volunteers.urls')),
    path('attendance/', include('attendance.urls')),
    path('announcements/', include('announcements.urls')),
]
