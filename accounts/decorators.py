"""Role-based access control decorators and helpers for VolunteerConnect."""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from .models import AuditLog, log_audit


def user_has_role(user, *allowed_roles):
    """Return True if user is authenticated and holds one of the allowed roles (or is superuser)."""
    if not getattr(user, 'is_authenticated', False):
        return False
    if user.is_superuser:
        return True
    return user.role in allowed_roles


def role_required(*allowed_roles):
    """
    Restrict a view to users with one of the specified roles.

    Returns HTTP 403 Forbidden (and logs an AuditLog REJECTED entry)
    when an authenticated user lacks the required role.
    """

    def decorator(view_func):
        @login_required
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if user_has_role(request.user, *allowed_roles):
                return view_func(request, *args, **kwargs)

            log_audit(
                actor=request.user,
                action_type='UNAUTHORIZED_ACCESS',
                target_model='Route',
                target_id=request.path,
                old_state={'role': request.user.role},
                new_state={'required_roles': list(allowed_roles)},
                result=AuditLog.RESULT_REJECTED,
                details=f'Access denied for {request.user.username} ({request.user.role}) on {request.path}',
            )
            return render(
                request,
                '403.html',
                {
                    'required_roles': allowed_roles,
                    'attempted_path': request.path,
                },
                status=403,
            )

        return _wrapped

    return decorator
