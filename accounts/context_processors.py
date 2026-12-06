"""Template context processors for navigation badges and role helpers."""

from announcements.models import Announcement


def navigation_context(request):
    """Provide active announcement count and user role flags to all templates."""
    if not getattr(request, 'user', None) or not request.user.is_authenticated:
        return {
            'active_announcements_count': 0,
        }
    return {
        'active_announcements_count': Announcement.objects.filter(is_active=True).count(),
    }
