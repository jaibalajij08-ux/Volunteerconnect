"""Shared dashboard analytics and live snapshot services."""

from django.db.models import Count, Q
from django.utils import timezone

from announcements.models import Announcement
from attendance.models import Attendance
from events.models import Event, Shift, Zone
from volunteers.models import Signup

from .models import User


def get_live_dashboard_payload():
    """Build real-time KPI statistics, lists, and chart datasets for dashboards."""
    now = timezone.localtime()
    today = now.date()

    total_volunteers = User.objects.filter(role=User.ROLE_VOLUNTEER, is_active=True).count()
    total_events = Event.objects.exclude(status=Event.STATUS_CANCELLED).count()

    shifts_with_counts = (
        Shift.objects.select_related('event', 'zone')
        .annotate(
            _confirmed_count=Count('signups', filter=Q(signups__status=Signup.STATUS_CONFIRMED))
        )
    )

    active_shifts_qs = shifts_with_counts.filter(status__in=[Shift.STATUS_OPEN, Shift.STATUS_FULL])
    active_shifts = active_shifts_qs.count()
    completed_shifts = Shift.objects.filter(status=Shift.STATUS_COMPLETED).count()
    cancelled_shifts = Shift.objects.filter(status=Shift.STATUS_CANCELLED).count()
    open_shifts_count = Shift.objects.filter(status=Shift.STATUS_OPEN).count()
    full_shifts_count = Shift.objects.filter(status=Shift.STATUS_FULL).count()

    available_vacancies = sum(
        max(0, shift.capacity - shift._confirmed_count)
        for shift in active_shifts_qs
        if shift.status == Shift.STATUS_OPEN
    )

    present_count = Attendance.objects.filter(status=Attendance.STATUS_PRESENT).count()
    absent_count = Attendance.objects.filter(status=Attendance.STATUS_ABSENT).count()
    pending_count = Attendance.objects.filter(status=Attendance.STATUS_PENDING).count()
    marked_total = present_count + absent_count
    attendance_rate = round((present_count / marked_total) * 100, 1) if marked_total > 0 else 0.0

    upcoming_shifts_qs = (
        shifts_with_counts.filter(
            date__gte=today,
            status__in=[Shift.STATUS_OPEN, Shift.STATUS_FULL],
        )
        .order_by('date', 'start_time', 'id')[:8]
    )

    upcoming_shifts = [
        {
            'id': s.id,
            'title': s.title,
            'event_id': s.event_id,
            'event_title': s.event.title,
            'zone_name': s.zone.name,
            'date': s.date.strftime('%Y-%m-%d'),
            'date_display': s.date.strftime('%b %d, %Y'),
            'time_display': f'{s.start_time:%H:%M} - {s.end_time:%H:%M}',
            'capacity': s.capacity,
            'confirmed_count': s._confirmed_count,
            'vacancies': max(0, s.capacity - s._confirmed_count),
            'status': s.status,
            'status_display': s.get_status_display(),
        }
        for s in upcoming_shifts_qs
    ]

    recent_signups_qs = (
        Signup.objects.select_related('volunteer', 'shift', 'shift__event', 'shift__zone')
        .order_by('-updated_at', '-id')[:8]
    )
    recent_registrations = [
        {
            'id': reg.id,
            'volunteer_name': reg.volunteer.display_name,
            'volunteer_username': reg.volunteer.username,
            'shift_title': reg.shift.title,
            'event_title': reg.shift.event.title,
            'zone_name': reg.shift.zone.name,
            'status': reg.status,
            'status_display': reg.get_status_display(),
            'timestamp': timezone.localtime(reg.updated_at).strftime('%b %d, %H:%M:%S'),
        }
        for reg in recent_signups_qs
    ]

    recent_announcements_qs = (
        Announcement.objects.select_related('created_by', 'event', 'zone')
        .filter(is_active=True)[:5]
    )
    recent_announcements = [
        {
            'id': ann.id,
            'title': ann.title,
            'message': ann.message,
            'priority': ann.priority,
            'priority_display': ann.get_priority_display(),
            'created_by': ann.created_by.display_name if ann.created_by else 'Organizer',
            'created_at': timezone.localtime(ann.created_at).strftime('%b %d, %H:%M'),
        }
        for ann in recent_announcements_qs
    ]

    zones_stats = list(
        Zone.objects.annotate(
            confirmed_signups=Count(
                'shifts__signups',
                filter=Q(shifts__signups__status=Signup.STATUS_CONFIRMED),
            )
        ).order_by('id')
    )

    return {
        'last_updated': now.isoformat(),
        'last_updated_display': now.strftime('%b %d, %Y %I:%M:%S %p'),
        'stats': {
            'total_volunteers': total_volunteers,
            'total_events': total_events,
            'active_shifts': active_shifts,
            'available_vacancies': available_vacancies,
            'completed_shifts': completed_shifts,
            'attendance_rate': attendance_rate,
            'present_count': present_count,
            'absent_count': absent_count,
            'pending_count': pending_count,
            'marked_total': marked_total,
        },
        'upcoming_shifts': upcoming_shifts,
        'recent_registrations': recent_registrations,
        'recent_announcements': recent_announcements,
        'charts': {
            'shift_status': {
                'labels': ['Open', 'Full', 'Completed', 'Cancelled'],
                'values': [open_shifts_count, full_shifts_count, completed_shifts, cancelled_shifts],
            },
            'zone_signups': {
                'labels': [z.name for z in zones_stats] or ['No Zones'],
                'values': [z.confirmed_signups for z in zones_stats] or [0],
            },
            'attendance': {
                'labels': ['Present', 'Absent', 'Pending'],
                'values': [present_count, absent_count, pending_count],
            },
        },
    }
