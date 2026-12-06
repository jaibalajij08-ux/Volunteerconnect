"""Views for Zones, Events, and Shift management."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, ProtectedError, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.decorators import role_required
from accounts.models import AuditLog, User, log_audit
from volunteers.models import Signup

from .forms import EventForm, ShiftForm, ZoneForm
from .models import Event, Shift, Zone


@login_required
def event_list_view(request):
    """Display upcoming and past events with search and zone filters."""
    status_filter = request.GET.get('status', '').strip()
    zone_filter = request.GET.get('zone', '').strip()
    search_query = request.GET.get('q', '').strip()

    events_qs = (
        Event.objects.select_related('zone', 'created_by')
        .annotate(
            total_shifts=Count('shifts', distinct=True),
            open_shifts=Count('shifts', filter=Q(shifts__status=Shift.STATUS_OPEN), distinct=True),
        )
        .order_by('start_date', 'id')
    )
    if status_filter:
        events_qs = events_qs.filter(status=status_filter)
    if zone_filter:
        events_qs = events_qs.filter(zone_id=zone_filter)
    if search_query:
        events_qs = events_qs.filter(
            Q(title__icontains=search_query)
            | Q(location__icontains=search_query)
            | Q(description__icontains=search_query)
        )

    return render(
        request,
        'events/event_list.html',
        {
            'events': events_qs,
            'zones': Zone.objects.all(),
            'status_choices': Event.STATUS_CHOICES,
            'status_filter': status_filter,
            'zone_filter': zone_filter,
            'search_query': search_query,
            'today': timezone.localdate(),
        },
    )


@login_required
def event_detail_view(request, event_id):
    """Display event details, scheduled shifts, and vacancies."""
    event = get_object_or_404(Event.objects.select_related('zone', 'created_by'), pk=event_id)
    shifts = (
        event.shifts.select_related('zone')
        .annotate(_confirmed_count=Count('signups', filter=Q(signups__status=Signup.STATUS_CONFIRMED)))
        .order_by('date', 'start_time', 'id')
    )
    user_shift_ids = set()
    if request.user.is_volunteer:
        user_shift_ids = set(
            Signup.objects.filter(
                volunteer=request.user,
                status=Signup.STATUS_CONFIRMED,
                shift__event=event,
            ).values_list('shift_id', flat=True)
        )

    return render(
        request,
        'events/event_detail.html',
        {
            'event': event,
            'shifts': shifts,
            'user_shift_ids': user_shift_ids,
        },
    )


@role_required(User.ROLE_ORGANIZER, User.ROLE_ADMIN)
def event_create_view(request):
    """Create a new community event."""
    if request.method == 'POST':
        form = EventForm(request.POST)
        if form.is_valid():
            event = form.save(commit=False)
            event.created_by = request.user
            event.save()
            log_audit(
                actor=request.user,
                action_type='EVENT_CREATED',
                target_model='Event',
                target_id=event.id,
                old_state='',
                new_state={
                    'title': event.title,
                    'zone': event.zone.name,
                    'start_date': str(event.start_date),
                    'end_date': str(event.end_date),
                    'status': event.status,
                },
                result=AuditLog.RESULT_ACCEPTED,
                details=f'Created event "{event.title}".',
            )
            messages.success(request, f'Event "{event.title}" created successfully.')
            return redirect('events:event_detail', event_id=event.id)
        messages.error(request, 'Please fix the validation errors below.')
    else:
        form = EventForm()

    return render(
        request,
        'events/event_form.html',
        {'form': form, 'page_title': 'Create New Event', 'submit_label': 'Create Event'},
    )


@role_required(User.ROLE_ORGANIZER, User.ROLE_ADMIN)
def event_edit_view(request, event_id):
    """Edit an existing event."""
    event = get_object_or_404(Event, pk=event_id)
    old_state = {
        'title': event.title,
        'location': event.location,
        'zone': event.zone.name,
        'start_date': str(event.start_date),
        'end_date': str(event.end_date),
        'status': event.status,
    }
    if request.method == 'POST':
        form = EventForm(request.POST, instance=event)
        if form.is_valid():
            updated = form.save()
            new_state = {
                'title': updated.title,
                'location': updated.location,
                'zone': updated.zone.name,
                'start_date': str(updated.start_date),
                'end_date': str(updated.end_date),
                'status': updated.status,
            }
            log_audit(
                actor=request.user,
                action_type='EVENT_UPDATED',
                target_model='Event',
                target_id=updated.id,
                old_state=old_state,
                new_state=new_state,
                result=AuditLog.RESULT_ACCEPTED,
                details=f'Updated event "{updated.title}".',
            )
            messages.success(request, f'Event "{updated.title}" updated.')
            return redirect('events:event_detail', event_id=updated.id)
        messages.error(request, 'Please correct the errors below.')
    else:
        form = EventForm(instance=event)

    return render(
        request,
        'events/event_form.html',
        {'form': form, 'event': event, 'page_title': f'Edit Event: {event.title}', 'submit_label': 'Save Changes'},
    )


@role_required(User.ROLE_ORGANIZER, User.ROLE_ADMIN)
def event_delete_view(request, event_id):
    """Delete an event after POST confirmation."""
    event = get_object_or_404(Event, pk=event_id)
    if request.method == 'POST':
        old_state = {'title': event.title, 'zone': event.zone.name, 'status': event.status}
        title = event.title
        ev_id = event.id
        event.delete()
        log_audit(
            actor=request.user,
            action_type='EVENT_DELETED',
            target_model='Event',
            target_id=ev_id,
            old_state=old_state,
            new_state='',
            result=AuditLog.RESULT_ACCEPTED,
            details=f'Deleted event "{title}".',
        )
        messages.success(request, f'Event "{title}" deleted.')
        return redirect('events:event_list')

    return render(request, 'events/event_confirm_delete.html', {'event': event})


@role_required(User.ROLE_ADMIN, User.ROLE_ORGANIZER)
def zone_list_view(request):
    """List operational zones and assigned Zone Leads."""
    zones = Zone.objects.select_related('lead').annotate(
        event_count=Count('events', distinct=True),
        shift_count=Count('shifts', distinct=True),
    )
    return render(request, 'events/zone_list.html', {'zones': zones})


@role_required(User.ROLE_ADMIN)
def zone_create_view(request):
    """Admin-only view to create a new operational zone."""
    if request.method == 'POST':
        form = ZoneForm(request.POST)
        if form.is_valid():
            zone = form.save()
            log_audit(
                actor=request.user,
                action_type='ZONE_CREATED',
                target_model='Zone',
                target_id=zone.id,
                old_state='',
                new_state={'name': zone.name, 'code': zone.code, 'lead': zone.lead.username if zone.lead else None},
                result=AuditLog.RESULT_ACCEPTED,
                details=f'Created zone {zone.name} ({zone.code}).',
            )
            messages.success(request, f'Zone "{zone.name}" created.')
            return redirect('events:zone_list')
        messages.error(request, 'Please correct the errors below.')
    else:
        form = ZoneForm()

    return render(
        request,
        'events/zone_form.html',
        {'form': form, 'page_title': 'Create Operational Zone', 'submit_label': 'Create Zone'},
    )


@role_required(User.ROLE_ADMIN)
def zone_edit_view(request, zone_id):
    """Admin-only view to update a zone or assign its Zone Lead."""
    zone = get_object_or_404(Zone, pk=zone_id)
    old_state = {'name': zone.name, 'code': zone.code, 'lead': zone.lead.username if zone.lead else None}
    if request.method == 'POST':
        form = ZoneForm(request.POST, instance=zone)
        if form.is_valid():
            updated = form.save()
            new_state = {'name': updated.name, 'code': updated.code, 'lead': updated.lead.username if updated.lead else None}
            log_audit(
                actor=request.user,
                action_type='ZONE_UPDATED',
                target_model='Zone',
                target_id=updated.id,
                old_state=old_state,
                new_state=new_state,
                result=AuditLog.RESULT_ACCEPTED,
                details=f'Updated zone {updated.name}.',
            )
            messages.success(request, f'Zone "{updated.name}" updated.')
            return redirect('events:zone_list')
        messages.error(request, 'Please correct the errors below.')
    else:
        form = ZoneForm(instance=zone)

    return render(
        request,
        'events/zone_form.html',
        {'form': form, 'zone': zone, 'page_title': f'Edit Zone: {zone.name}', 'submit_label': 'Save Zone'},
    )


@role_required(User.ROLE_ADMIN)
def zone_delete_view(request, zone_id):
    """Admin-only view to delete an unused zone."""
    zone = get_object_or_404(Zone, pk=zone_id)
    if request.method == 'POST':
        try:
            old_state = {'name': zone.name, 'code': zone.code}
            name = zone.name
            zid = zone.id
            zone.delete()
            log_audit(
                actor=request.user,
                action_type='ZONE_DELETED',
                target_model='Zone',
                target_id=zid,
                old_state=old_state,
                new_state='',
                result=AuditLog.RESULT_ACCEPTED,
                details=f'Deleted zone {name}.',
            )
            messages.success(request, f'Zone "{name}" deleted.')
        except ProtectedError:
            log_audit(
                actor=request.user,
                action_type='ZONE_DELETED',
                target_model='Zone',
                target_id=zone.id,
                old_state={'name': zone.name},
                new_state='',
                result=AuditLog.RESULT_REJECTED,
                details=f'Cannot delete zone {zone.name} because events or shifts still reference it.',
            )
            messages.error(request, f'Zone "{zone.name}" cannot be deleted while events or shifts belong to it.')
        return redirect('events:zone_list')

    return render(request, 'events/zone_confirm_delete.html', {'zone': zone})


@role_required(User.ROLE_ORGANIZER, User.ROLE_ADMIN, User.ROLE_ZONE_LEAD)
def shift_manage_view(request):
    """Manage shifts (Organizers/Admins) or monitor assigned-zone shifts (Zone Leads)."""
    status_filter = request.GET.get('status', '').strip()
    event_filter = request.GET.get('event', '').strip()

    shifts_qs = (
        Shift.objects.select_related('event', 'zone')
        .annotate(_confirmed_count=Count('signups', filter=Q(signups__status=Signup.STATUS_CONFIRMED)))
        .order_by('date', 'start_time', 'id')
    )
    if request.user.is_zone_lead and not request.user.is_admin_role:
        shifts_qs = shifts_qs.filter(zone__lead=request.user)

    if status_filter:
        shifts_qs = shifts_qs.filter(status=status_filter)
    if event_filter:
        shifts_qs = shifts_qs.filter(event_id=event_filter)

    return render(
        request,
        'events/shift_manage.html',
        {
            'shifts': shifts_qs,
            'events_list': Event.objects.all(),
            'status_choices': Shift.STATUS_CHOICES,
            'status_filter': status_filter,
            'event_filter': event_filter,
            'can_edit_shifts': request.user.is_organizer or request.user.is_admin_role,
        },
    )


@role_required(User.ROLE_ORGANIZER, User.ROLE_ADMIN)
def shift_create_view(request):
    """Create a shift for an event."""
    initial = {}
    event_param = request.GET.get('event')
    if event_param:
        ev = Event.objects.filter(pk=event_param).first()
        if ev:
            initial = {'event': ev, 'zone': ev.zone, 'date': ev.start_date}

    if request.method == 'POST':
        form = ShiftForm(request.POST)
        if form.is_valid():
            shift = form.save(commit=False)
            shift.created_by = request.user
            shift.save()
            log_audit(
                actor=request.user,
                action_type='SHIFT_CREATED',
                target_model='Shift',
                target_id=shift.id,
                old_state='',
                new_state={
                    'title': shift.title,
                    'event': shift.event.title,
                    'zone': shift.zone.name,
                    'date': str(shift.date),
                    'capacity': shift.capacity,
                    'status': shift.status,
                },
                result=AuditLog.RESULT_ACCEPTED,
                details=f'Created shift "{shift.title}" for event "{shift.event.title}".',
            )
            messages.success(request, f'Shift "{shift.title}" created.')
            return redirect('events:shift_manage')
        messages.error(request, 'Please correct the shift validation errors below.')
    else:
        form = ShiftForm(initial=initial)

    return render(
        request,
        'events/shift_form.html',
        {'form': form, 'page_title': 'Create Volunteer Shift', 'submit_label': 'Create Shift'},
    )


@role_required(User.ROLE_ORGANIZER, User.ROLE_ADMIN)
def shift_edit_view(request, shift_id):
    """Update shift schedule, capacity, or status."""
    shift = get_object_or_404(Shift, pk=shift_id)
    old_state = {
        'title': shift.title,
        'date': str(shift.date),
        'start_time': str(shift.start_time),
        'end_time': str(shift.end_time),
        'capacity': shift.capacity,
        'status': shift.status,
    }
    if request.method == 'POST':
        form = ShiftForm(request.POST, instance=shift)
        if form.is_valid():
            updated = form.save()
            updated.sync_status(save=True)
            new_state = {
                'title': updated.title,
                'date': str(updated.date),
                'start_time': str(updated.start_time),
                'end_time': str(updated.end_time),
                'capacity': updated.capacity,
                'status': updated.status,
            }
            log_audit(
                actor=request.user,
                action_type='SHIFT_UPDATED',
                target_model='Shift',
                target_id=updated.id,
                old_state=old_state,
                new_state=new_state,
                result=AuditLog.RESULT_ACCEPTED,
                details=f'Updated shift "{updated.title}".',
            )
            messages.success(request, f'Shift "{updated.title}" updated.')
            return redirect('events:shift_manage')
        messages.error(request, 'Please fix the errors highlighted below.')
    else:
        form = ShiftForm(instance=shift)

    return render(
        request,
        'events/shift_form.html',
        {'form': form, 'shift': shift, 'page_title': f'Edit Shift: {shift.title}', 'submit_label': 'Save Shift'},
    )


@role_required(User.ROLE_ORGANIZER, User.ROLE_ADMIN)
def shift_delete_view(request, shift_id):
    """Delete a shift after POST confirmation."""
    shift = get_object_or_404(Shift, pk=shift_id)
    if request.method == 'POST':
        old_state = {'title': shift.title, 'event': shift.event.title, 'date': str(shift.date)}
        title = shift.title
        sid = shift.id
        shift.delete()
        log_audit(
            actor=request.user,
            action_type='SHIFT_DELETED',
            target_model='Shift',
            target_id=sid,
            old_state=old_state,
            new_state='',
            result=AuditLog.RESULT_ACCEPTED,
            details=f'Deleted shift "{title}".',
        )
        messages.success(request, f'Shift "{title}" deleted.')
        return redirect('events:shift_manage')

    return render(request, 'events/shift_confirm_delete.html', {'shift': shift})


@role_required(User.ROLE_ORGANIZER, User.ROLE_ADMIN, User.ROLE_ZONE_LEAD)
def shift_volunteers_view(request, shift_id):
    """View volunteers registered for a specific shift (with Zone Lead zone scoping)."""
    shift = get_object_or_404(Shift.objects.select_related('event', 'zone'), pk=shift_id)
    if request.user.is_zone_lead and not request.user.is_admin_role and shift.zone.lead_id != request.user.id:
        log_audit(
            actor=request.user,
            action_type='UNAUTHORIZED_ACCESS',
            target_model='Shift',
            target_id=shift.id,
            old_state={'zone': shift.zone.name},
            new_state={},
            result=AuditLog.RESULT_REJECTED,
            details=f'Zone Lead {request.user.username} attempted to view shift in unassigned zone {shift.zone.name}.',
        )
        return render(
            request,
            '403.html',
            {'required_roles': ['Assigned Zone Lead', 'Organizer', 'Administrator'], 'attempted_path': request.path},
            status=403,
        )

    signups = (
        Signup.objects.select_related('volunteer', 'attendance')
        .filter(shift=shift)
        .order_by('status', 'registered_at')
    )
    return render(
        request,
        'events/shift_volunteers.html',
        {
            'shift': shift,
            'signups': signups,
        },
    )
