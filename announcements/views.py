"""Views for viewing and publishing community announcements."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import role_required
from accounts.models import AuditLog, User, log_audit

from .forms import AnnouncementForm
from .models import Announcement


@login_required
def announcement_list_view(request):
    """Display announcements to all signed-in users, with publish panel for Organizers/Admins."""
    priority_filter = request.GET.get('priority', '').strip()
    can_publish = request.user.is_organizer or request.user.is_admin_role

    announcements_qs = Announcement.objects.select_related('created_by', 'event', 'zone')
    if not can_publish:
        announcements_qs = announcements_qs.filter(is_active=True)
    if priority_filter:
        announcements_qs = announcements_qs.filter(priority=priority_filter)

    form = AnnouncementForm() if can_publish else None
    return render(
        request,
        'announcements/announcement_list.html',
        {
            'announcements': announcements_qs,
            'priority_choices': Announcement.PRIORITY_CHOICES,
            'priority_filter': priority_filter,
            'can_publish': can_publish,
            'form': form,
        },
    )


@role_required(User.ROLE_ORGANIZER, User.ROLE_ADMIN)
@require_POST
def announcement_create_view(request):
    """Publish a new announcement."""
    form = AnnouncementForm(request.POST)
    if form.is_valid():
        announcement = form.save(commit=False)
        announcement.created_by = request.user
        announcement.save()
        log_audit(
            actor=request.user,
            action_type='ANNOUNCEMENT_PUBLISHED',
            target_model='Announcement',
            target_id=announcement.id,
            old_state='',
            new_state={
                'title': announcement.title,
                'priority': announcement.priority,
                'is_active': announcement.is_active,
            },
            result=AuditLog.RESULT_ACCEPTED,
            details=f'Published announcement "{announcement.title}".',
        )
        messages.success(request, f'Announcement "{announcement.title}" published.')
    else:
        messages.error(request, 'Please provide a valid title and message for the announcement.')
    return redirect('announcements:announcement_list')


@role_required(User.ROLE_ORGANIZER, User.ROLE_ADMIN)
@require_POST
def announcement_delete_view(request, announcement_id):
    """Delete an announcement."""
    announcement = get_object_or_404(Announcement, pk=announcement_id)
    old_state = {'title': announcement.title, 'priority': announcement.priority}
    title = announcement.title
    aid = announcement.id
    announcement.delete()
    log_audit(
        actor=request.user,
        action_type='ANNOUNCEMENT_DELETED',
        target_model='Announcement',
        target_id=aid,
        old_state=old_state,
        new_state='',
        result=AuditLog.RESULT_ACCEPTED,
        details=f'Deleted announcement "{title}".',
    )
    messages.success(request, f'Announcement "{title}" removed.')
    return redirect('announcements:announcement_list')
