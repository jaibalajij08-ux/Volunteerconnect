"""URL routes for accounts, dashboards, live API, user management, and audit history."""

from django.urls import path

from . import views

app_name = 'accounts'

urlpatterns = [
    path('', views.home_view, name='home'),
    path('accounts/register/', views.register_view, name='register'),
    path('accounts/login/', views.login_view, name='login'),
    path('accounts/logout/', views.logout_view, name='logout'),
    path('accounts/users/', views.user_management_view, name='user_management'),
    path('accounts/users/<int:user_id>/role/', views.update_user_role_view, name='update_user_role'),
    path('accounts/audit-history/', views.audit_history_view, name='audit_history'),
    path('dashboard/', views.dashboard_main_view, name='dashboard_main'),
    path('dashboard/volunteer/', views.dashboard_volunteer_view, name='dashboard_volunteer'),
    path('dashboard/organizer/', views.dashboard_organizer_view, name='dashboard_organizer'),
    path('dashboard/zone-lead/', views.dashboard_zone_lead_view, name='dashboard_zone_lead'),
    path('dashboard/admin/', views.dashboard_admin_view, name='dashboard_admin'),
    path('dashboard/api/live-stats/', views.live_dashboard_stats_api, name='live_dashboard_stats_api'),
]
