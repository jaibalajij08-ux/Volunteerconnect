"""Views for browsing available shifts, registering, cancelling, and viewing schedule."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import role_required
from accounts.models import User
from events.models import Shift, Zone

from .models import Signup
from .services import cancel_volunteer_signup, register_volunteer_for_shift


@login_required
def available_shifts_view(request):
    """Display all shifts with live vacancies, filters, and registration actions."""
    zone_filter = request.GET.get('zone', '').strip()
    status_filter = request.GET.get('status', '').strip()
    search_query = request.GET.get('q', '').strip()

    shifts_qs = (
        Shift.objects.select_related('event', 'zone')
        .annotate(_confirmed_count=Count('signups', filter=Q(signups__status=Signup.STATUS_CONFIRMED)))
        .order_by('date', 'start_time', 'id')
    )
    if zone_filter:
        shifts_qs = shifts_qs.filter(zone_id=zone_filter)
    if status_filter:
        shifts_qs = shifts_qs.filter(status=status_filter)
    if search_query:
        shifts_qs = shifts_qs.filter(
            Q(title__icontains=search_query)
            | Q(event__title__icontains=search_query)
            | Q(zone__name__icontains=search_query)
        )

    my_signup_map = {}
    if request.user.is_volunteer:
        for signup in Signup.objects.filter(volunteer=request.user, status=Signup.STATUS_CONFIRMED):
            my_signup_map[signup.shift_id] = signup.id

    shifts_list = list(shifts_qs)
    for shift in shifts_list:
        shift.user_signup_id = my_signup_map.get(shift.id)

    return render(
        request,
        'volunteers/available_shifts.html',
        {
            'shifts': shifts_list,
            'zones': Zone.objects.all(),
            'status_choices': Shift.STATUS_CHOICES,
            'zone_filter': zone_filter,
            'status_filter': status_filter,
            'search_query': search_query,
            'now_display': timezone.localtime().strftime('%b %d, %Y %I:%M:%S %p'),
        },
    )


@login_required
def available_shifts_api(request):
    """AJAX polling endpoint returning live shift vacancies and statuses."""
    now = timezone.localtime()
    shifts_qs = (
        Shift.objects.select_related('event', 'zone')
        .annotate(_confirmed_count=Count('signups', filter=Q(signups__status=Signup.STATUS_CONFIRMED)))
        .order_by('date', 'start_time', 'id')
    )
    data = [
        {
            'id': s.id,
            'confirmed_count': s._confirmed_count,
            'capacity': s.capacity,
            'vacancies': s.available_vacancies,
            'status': s.status,
            'status_display': s.get_status_display(),
        }
        for s in shifts_qs
    ]
    return JsonResponse(
        {
            'last_updated_display': now.strftime('%b %d, %Y %I:%M:%S %p'),
            'shifts': data,
        }
    )


@role_required(User.ROLE_VOLUNTEER)
@require_POST
def register_shift_view(request, shift_id):
    """Register the logged-in volunteer for a shift."""
    notes = request.POST.get('notes', '').strip()
    success, message_text, _ = register_volunteer_for_shift(request.user, shift_id, notes=notes)
    if success:
        messages.success(request, message_text)
    else:
        messages.error(request, message_text)

    next_url = request.POST.get('next')
    if next_url and next_url.startswith('/'):
        return redirect(next_url)
    return redirect('volunteers:available_shifts')


@role_required(User.ROLE_VOLUNTEER, User.ROLE_ADMIN)
@require_POST
def cancel_signup_view(request, signup_id):
    """Cancel a confirmed shift registration."""
    success, message_text = cancel_volunteer_signup(request.user, signup_id)
    if success:
        messages.success(request, message_text)
    else:
        messages.error(request, message_text)

    next_url = request.POST.get('next')
    if next_url and next_url.startswith('/'):
        return redirect(next_url)
    return redirect('volunteers:my_schedule')


@role_required(User.ROLE_VOLUNTEER, User.ROLE_ADMIN)
def my_schedule_view(request):
    """Display the volunteer's confirmed schedule and past/cancelled history."""
    today = timezone.localdate()
    confirmed_signups = (
        Signup.objects.select_related('shift', 'shift__event', 'shift__zone', 'attendance')
        .filter(volunteer=request.user, status=Signup.STATUS_CONFIRMED)
        .order_by('shift__date', 'shift__start_time')
    )
    upcoming_signups = confirmed_signups.filter(shift__date__gte=today)
    past_signups = confirmed_signups.filter(shift__date__lt=today)
    cancelled_signups = (
        Signup.objects.select_related('shift', 'shift__event', 'shift__zone')
        .filter(volunteer=request.user, status=Signup.STATUS_CANCELLED)
        .order_by('-cancelled_at')[:15]
    )

    return render(
        request,
        'volunteers/my_schedule.html',
        {
            'upcoming_signups': upcoming_signups,
            'past_signups': past_signups,
            'cancelled_signups': cancelled_signups,
        },
    )
