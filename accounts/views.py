"""Views for authentication, role dashboards, user management, and audit history."""

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from announcements.models import Announcement
from attendance.models import Attendance
from events.models import Event, Shift, Zone
from volunteers.models import Signup

from .decorators import role_required
from .forms import LoginForm, UserRoleUpdateForm, VolunteerRegistrationForm
from .models import AuditLog, User, log_audit
from .services import get_live_dashboard_payload


def home_view(request):
    """Public landing page highlighting upcoming community events and open shifts."""
    today = timezone.localdate()
    payload = get_live_dashboard_payload()
    upcoming_events = (
        Event.objects.select_related('zone')
        .filter(end_date__gte=today)
        .exclude(status=Event.STATUS_CANCELLED)
        .order_by('start_date', 'id')[:4]
    )
    open_shifts = (
        Shift.objects.select_related('event', 'zone')
        .annotate(_confirmed_count=Count('signups', filter=Q(signups__status=Signup.STATUS_CONFIRMED)))
        .filter(date__gte=today, status=Shift.STATUS_OPEN)
        .order_by('date', 'start_time', 'id')[:4]
    )
    return render(
        request,
        'home.html',
        {
            'hide_sidebar': True,
            'stats': payload['stats'],
            'upcoming_events': upcoming_events,
            'open_shifts': open_shifts,
        },
    )


def register_view(request):
    """Register a new Volunteer account with Django password hashing."""
    if request.user.is_authenticated:
        return redirect(request.user.get_role_dashboard_url_name())

    if request.method == 'POST':
        form = VolunteerRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            log_audit(
                actor=user,
                action_type='USER_REGISTERED',
                target_model='User',
                target_id=user.id,
                old_state='',
                new_state={'username': user.username, 'role': user.role, 'email': user.email},
                result=AuditLog.RESULT_ACCEPTED,
                details=f'New volunteer account registered: {user.username}',
            )
            login(request, user)
            messages.success(
                request,
                f'Welcome to VolunteerConnect, {user.display_name}! Your Volunteer account is ready.',
            )
            return redirect('accounts:dashboard_volunteer')
        messages.error(request, 'Please correct the errors highlighted below.')
    else:
        form = VolunteerRegistrationForm()

    return render(request, 'accounts/register.html', {'form': form})


def login_view(request):
    """Authenticate a user and route them to their role dashboard."""
    if request.user.is_authenticated:
        return redirect(request.user.get_role_dashboard_url_name())

    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            log_audit(
                actor=user,
                action_type='USER_LOGIN',
                target_model='User',
                target_id=user.id,
                old_state='',
                new_state={'role': user.role},
                result=AuditLog.RESULT_ACCEPTED,
                details=f'Successful login for {user.username}',
            )
            messages.success(request, f'Signed in as {user.display_name} ({user.get_role_display()}).')
            next_url = request.POST.get('next') or request.GET.get('next')
            if next_url and next_url.startswith('/'):
                return redirect(next_url)
            return redirect(user.get_role_dashboard_url_name())

        attempted_username = request.POST.get('username', '').strip()
        log_audit(
            actor=None,
            action_type='USER_LOGIN',
            target_model='User',
            target_id=attempted_username,
            old_state='',
            new_state={'attempted_username': attempted_username},
            result=AuditLog.RESULT_REJECTED,
            details=f'Failed login attempt for username "{attempted_username}".',
        )
        messages.error(request, 'Invalid username or password. Please try again.')
    else:
        form = LoginForm(request)

    return render(request, 'accounts/login.html', {'form': form, 'next': request.GET.get('next', '')})


@require_POST
def logout_view(request):
    """Log out the current user safely via POST."""
    if request.user.is_authenticated:
        log_audit(
            actor=request.user,
            action_type='USER_LOGOUT',
            target_model='User',
            target_id=request.user.id,
            old_state={'username': request.user.username},
            new_state='',
            result=AuditLog.RESULT_ACCEPTED,
            details=f'User {request.user.username} logged out.',
        )
    logout(request)
    messages.info(request, 'You have been signed out.')
    return redirect('accounts:home')


@login_required
def dashboard_main_view(request):
    """Shared live coordination overview dashboard for all signed-in users."""
    payload = get_live_dashboard_payload()
    return render(
        request,
        'accounts/dashboard_main.html',
        {
            'payload': payload,
            'stats': payload['stats'],
            'upcoming_shifts': payload['upcoming_shifts'],
            'recent_registrations': payload['recent_registrations'],
            'recent_announcements': payload['recent_announcements'],
            'role_dashboard_url': request.user.get_role_dashboard_url_name(),
        },
    )


@role_required(User.ROLE_VOLUNTEER, User.ROLE_ADMIN)
def dashboard_volunteer_view(request):
    """Volunteer dashboard showing personal schedule, open shifts, and attendance."""
    payload = get_live_dashboard_payload()
    today = timezone.localdate()

    my_signups = (
        Signup.objects.select_related('shift', 'shift__event', 'shift__zone', 'attendance')
        .filter(volunteer=request.user, status=Signup.STATUS_CONFIRMED)
        .order_by('shift__date', 'shift__start_time')
    )
    my_upcoming_signups = my_signups.filter(shift__date__gte=today)[:6]

    registered_shift_ids = set(my_signups.values_list('shift_id', flat=True))
    recommended_shifts = (
        Shift.objects.select_related('event', 'zone')
        .annotate(_confirmed_count=Count('signups', filter=Q(signups__status=Signup.STATUS_CONFIRMED)))
        .filter(date__gte=today, status=Shift.STATUS_OPEN)
        .exclude(id__in=registered_shift_ids)
        .order_by('date', 'start_time')[:5]
    )

    my_present = Attendance.objects.filter(volunteer=request.user, status=Attendance.STATUS_PRESENT).count()
    my_absent = Attendance.objects.filter(volunteer=request.user, status=Attendance.STATUS_ABSENT).count()
    my_pending = Attendance.objects.filter(volunteer=request.user, status=Attendance.STATUS_PENDING).count()

    return render(
        request,
        'accounts/dashboard_volunteer.html',
        {
            'payload': payload,
            'stats': payload['stats'],
            'my_upcoming_signups': my_upcoming_signups,
            'my_total_signups': my_signups.count(),
            'recommended_shifts': recommended_shifts,
            'my_present': my_present,
            'my_absent': my_absent,
            'my_pending': my_pending,
            'recent_announcements': payload['recent_announcements'],
        },
    )


@role_required(User.ROLE_ORGANIZER, User.ROLE_ADMIN)
def dashboard_organizer_view(request):
    """Organizer dashboard focused on event operations, shift capacities, and announcements."""
    payload = get_live_dashboard_payload()
    managed_events = (
        Event.objects.select_related('zone')
        .annotate(shift_count=Count('shifts'))
        .order_by('start_date', 'id')[:6]
    )
    shifts_attention = (
        Shift.objects.select_related('event', 'zone')
        .annotate(_confirmed_count=Count('signups', filter=Q(signups__status=Signup.STATUS_CONFIRMED)))
        .filter(status__in=[Shift.STATUS_OPEN, Shift.STATUS_FULL])
        .order_by('date', 'start_time')[:8]
    )
    return render(
        request,
        'accounts/dashboard_organizer.html',
        {
            'payload': payload,
            'stats': payload['stats'],
            'managed_events': managed_events,
            'shifts_attention': shifts_attention,
            'recent_registrations': payload['recent_registrations'],
            'recent_announcements': payload['recent_announcements'],
        },
    )


@role_required(User.ROLE_ZONE_LEAD, User.ROLE_ADMIN)
def dashboard_zone_lead_view(request):
    """Zone Lead dashboard displaying assigned zones, zone shifts, and attendance."""
    payload = get_live_dashboard_payload()
    if request.user.is_admin_role:
        assigned_zones = Zone.objects.all()
    else:
        assigned_zones = Zone.objects.filter(lead=request.user)

    zone_shifts = (
        Shift.objects.select_related('event', 'zone')
        .annotate(_confirmed_count=Count('signups', filter=Q(signups__status=Signup.STATUS_CONFIRMED)))
        .filter(zone__in=assigned_zones)
        .order_by('date', 'start_time')[:10]
    )
    zone_volunteers = (
        User.objects.filter(
            role=User.ROLE_VOLUNTEER,
            shift_signups__status=Signup.STATUS_CONFIRMED,
            shift_signups__shift__zone__in=assigned_zones,
        )
        .distinct()
        .order_by('first_name', 'username')
    )
    pending_attendance = (
        Attendance.objects.select_related('volunteer', 'shift', 'shift__event', 'shift__zone')
        .filter(shift__zone__in=assigned_zones, status=Attendance.STATUS_PENDING)
        .order_by('shift__date', 'shift__start_time')[:10]
    )

    return render(
        request,
        'accounts/dashboard_zone_lead.html',
        {
            'payload': payload,
            'stats': payload['stats'],
            'assigned_zones': assigned_zones,
            'zone_shifts': zone_shifts,
            'zone_volunteers': zone_volunteers,
            'pending_attendance': pending_attendance,
        },
    )


@role_required(User.ROLE_ADMIN)
def dashboard_admin_view(request):
    """Administrator dashboard with full platform metrics, role counts, and recent audits."""
    payload = get_live_dashboard_payload()
    role_counts = {
        'volunteers': User.objects.filter(role=User.ROLE_VOLUNTEER).count(),
        'organizers': User.objects.filter(role=User.ROLE_ORGANIZER).count(),
        'zone_leads': User.objects.filter(role=User.ROLE_ZONE_LEAD).count(),
        'admins': User.objects.filter(role=User.ROLE_ADMIN).count(),
    }
    zones = Zone.objects.select_related('lead').annotate(
        event_count=Count('events', distinct=True),
        shift_count=Count('shifts', distinct=True),
    )
    recent_audits = AuditLog.objects.select_related('actor')[:8]
    return render(
        request,
        'accounts/dashboard_admin.html',
        {
            'payload': payload,
            'stats': payload['stats'],
            'role_counts': role_counts,
            'zones': zones,
            'recent_audits': recent_audits,
        },
    )


@login_required
def live_dashboard_stats_api(request):
    """AJAX polling endpoint returning fresh dashboard KPIs, lists, and chart data."""
    payload = get_live_dashboard_payload()
    return JsonResponse(payload)


@role_required(User.ROLE_ADMIN)
def user_management_view(request):
    """Admin view to list all accounts and assign roles."""
    role_filter = request.GET.get('role', '').strip()
    search_query = request.GET.get('q', '').strip()

    users_qs = User.objects.all().order_by('id')
    if role_filter:
        users_qs = users_qs.filter(role=role_filter)
    if search_query:
        users_qs = users_qs.filter(
            Q(username__icontains=search_query)
            | Q(first_name__icontains=search_query)
            | Q(last_name__icontains=search_query)
            | Q(email__icontains=search_query)
        )

    return render(
        request,
        'accounts/user_management.html',
        {
            'users_list': users_qs,
            'role_choices': User.ROLE_CHOICES,
            'role_filter': role_filter,
            'search_query': search_query,
        },
    )


@role_required(User.ROLE_ADMIN)
@require_POST
def update_user_role_view(request, user_id):
    """Admin-only POST handler to assign a user's role or toggle active status."""
    target_user = get_object_or_404(User, pk=user_id)
    old_state = {'role': target_user.role, 'is_active': target_user.is_active}

    form = UserRoleUpdateForm(request.POST, instance=target_user)
    if form.is_valid():
        if target_user.pk == request.user.pk and not form.cleaned_data['is_active']:
            log_audit(
                actor=request.user,
                action_type='USER_ROLE_UPDATED',
                target_model='User',
                target_id=target_user.id,
                old_state=old_state,
                new_state=form.cleaned_data,
                result=AuditLog.RESULT_REJECTED,
                details='Administrator cannot deactivate their own active account.',
            )
            messages.error(request, 'You cannot deactivate your own Administrator account.')
            return redirect('accounts:user_management')

        updated_user = form.save()
        new_state = {'role': updated_user.role, 'is_active': updated_user.is_active}
        log_audit(
            actor=request.user,
            action_type='USER_ROLE_UPDATED',
            target_model='User',
            target_id=updated_user.id,
            old_state=old_state,
            new_state=new_state,
            result=AuditLog.RESULT_ACCEPTED,
            details=f'Updated {updated_user.username} role to {updated_user.get_role_display()} (active={updated_user.is_active}).',
        )
        messages.success(
            request,
            f'Updated {updated_user.username}: role set to {updated_user.get_role_display()}.',
        )
    else:
        messages.error(request, 'Invalid role update request.')

    return redirect('accounts:user_management')


@role_required(User.ROLE_ADMIN)
def audit_history_view(request):
    """Admin-only view displaying filterable system audit history."""
    result_filter = request.GET.get('result', '').strip()
    action_filter = request.GET.get('action', '').strip()
    search_query = request.GET.get('q', '').strip()

    logs_qs = AuditLog.objects.select_related('actor').all()
    if result_filter:
        logs_qs = logs_qs.filter(result=result_filter)
    if action_filter:
        logs_qs = logs_qs.filter(action_type=action_filter)
    if search_query:
        logs_qs = logs_qs.filter(
            Q(actor_username__icontains=search_query)
            | Q(details__icontains=search_query)
            | Q(target_model__icontains=search_query)
            | Q(action_type__icontains=search_query)
        )

    action_types = AuditLog.objects.values_list('action_type', flat=True).distinct().order_by('action_type')

    return render(
        request,
        'accounts/audit_history.html',
        {
            'audit_logs': logs_qs[:200],
            'result_filter': result_filter,
            'action_filter': action_filter,
            'search_query': search_query,
            'action_types': action_types,
            'total_logs': AuditLog.objects.count(),
            'accepted_logs': AuditLog.objects.filter(result=AuditLog.RESULT_ACCEPTED).count(),
            'rejected_logs': AuditLog.objects.filter(result=AuditLog.RESULT_REJECTED).count(),
        },
    )
