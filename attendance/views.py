"""Views for tracking and updating volunteer attendance."""

from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import role_required
from accounts.models import AuditLog, User, log_audit
from events.models import Shift, Zone
from volunteers.models import Signup

from .models import Attendance


@role_required(User.ROLE_ZONE_LEAD, User.ROLE_ORGANIZER, User.ROLE_ADMIN)
def attendance_list_view(request):
    """Display attendance roster and history with role-based zone scoping."""
    zone_filter = request.GET.get('zone', '').strip()
    status_filter = request.GET.get('status', '').strip()
    shift_filter = request.GET.get('shift', '').strip()
    search_query = request.GET.get('q', '').strip()

    records_qs = (
        Attendance.objects.select_related(
            'volunteer',
            'shift',
            'shift__event',
            'shift__zone',
            'marked_by',
            'signup',
        )
        .filter(signup__status=Signup.STATUS_CONFIRMED)
        .order_by('shift__date', 'shift__start_time', 'volunteer__username')
    )

    assigned_zones = Zone.objects.all()
    if request.user.is_zone_lead and not request.user.is_admin_role:
        assigned_zones = Zone.objects.filter(lead=request.user)
        records_qs = records_qs.filter(shift__zone__in=assigned_zones)

    if zone_filter:
        records_qs = records_qs.filter(shift__zone_id=zone_filter)
    if status_filter:
        records_qs = records_qs.filter(status=status_filter)
    if shift_filter:
        records_qs = records_qs.filter(shift_id=shift_filter)
    if search_query:
        records_qs = records_qs.filter(
            Q(volunteer__username__icontains=search_query)
            | Q(volunteer__first_name__icontains=search_query)
            | Q(volunteer__last_name__icontains=search_query)
            | Q(shift__title__icontains=search_query)
        )

    shifts_qs = Shift.objects.select_related('event', 'zone').order_by('date', 'start_time')
    if request.user.is_zone_lead and not request.user.is_admin_role:
        shifts_qs = shifts_qs.filter(zone__in=assigned_zones)

    total_records = records_qs.count()
    present_count = records_qs.filter(status=Attendance.STATUS_PRESENT).count()
    absent_count = records_qs.filter(status=Attendance.STATUS_ABSENT).count()
    pending_count = records_qs.filter(status=Attendance.STATUS_PENDING).count()

    return render(
        request,
        'attendance/attendance_list.html',
        {
            'records': records_qs,
            'zones': assigned_zones,
            'shifts': shifts_qs,
            'status_choices': Attendance.STATUS_CHOICES,
            'zone_filter': zone_filter,
            'status_filter': status_filter,
            'shift_filter': shift_filter,
            'search_query': search_query,
            'can_mark': request.user.is_zone_lead or request.user.is_admin_role,
            'summary': {
                'total': total_records,
                'present': present_count,
                'absent': absent_count,
                'pending': pending_count,
            },
        },
    )


@role_required(User.ROLE_ZONE_LEAD, User.ROLE_ADMIN)
@require_POST
def mark_attendance_view(request, attendance_id):
    """Mark a volunteer as Present, Absent, or Pending on a shift."""
    attendance = get_object_or_404(
        Attendance.objects.select_related('volunteer', 'shift', 'shift__zone'),
        pk=attendance_id,
    )

    # Enforce zone ownership for Zone Leads.
    if request.user.is_zone_lead and not request.user.is_admin_role:
        if attendance.shift.zone.lead_id != request.user.id:
            log_audit(
                actor=request.user,
                action_type='ATTENDANCE_MARK_REJECTED',
                target_model='Attendance',
                target_id=attendance.id,
                old_state={'status': attendance.status, 'zone': attendance.shift.zone.name},
                new_state={'attempted_status': request.POST.get('status', '')},
                result=AuditLog.RESULT_REJECTED,
                details=f'Zone Lead {request.user.username} is not assigned to zone {attendance.shift.zone.name}.',
            )
            return render(
                request,
                '403.html',
                {'required_roles': ['Assigned Zone Lead', 'Administrator'], 'attempted_path': request.path},
                status=403,
            )

    new_status = request.POST.get('status', '').strip()
    notes = request.POST.get('notes', '').strip()
    valid_statuses = {Attendance.STATUS_PRESENT, Attendance.STATUS_ABSENT, Attendance.STATUS_PENDING}
    if new_status not in valid_statuses:
        log_audit(
            actor=request.user,
            action_type='ATTENDANCE_MARK_REJECTED',
            target_model='Attendance',
            target_id=attendance.id,
            old_state={'status': attendance.status},
            new_state={'status': new_status},
            result=AuditLog.RESULT_REJECTED,
            details=f'Invalid attendance status "{new_status}".',
        )
        messages.error(request, 'Invalid attendance status submitted.')
        return redirect('attendance:attendance_list')

    old_state = {'status': attendance.status, 'notes': attendance.notes}
    attendance.status = new_status
    attendance.marked_by = request.user
    attendance.marked_at = timezone.now()
    if notes or 'notes' in request.POST:
        attendance.notes = notes
    attendance.save()

    new_state = {'status': attendance.status, 'notes': attendance.notes, 'marked_by': request.user.username}
    log_audit(
        actor=request.user,
        action_type='ATTENDANCE_MARKED',
        target_model='Attendance',
        target_id=attendance.id,
        old_state=old_state,
        new_state=new_state,
        result=AuditLog.RESULT_ACCEPTED,
        details=f'Marked {attendance.volunteer.username} as {attendance.get_status_display()} for "{attendance.shift.title}".',
    )
    messages.success(
        request,
        f'Updated attendance for {attendance.volunteer.display_name} ({attendance.get_status_display()}).',
    )

    next_url = request.POST.get('next')
    if next_url and next_url.startswith('/'):
        return redirect(next_url)
    return redirect('attendance:attendance_list')
