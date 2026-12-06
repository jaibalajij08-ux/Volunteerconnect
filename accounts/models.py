"""Models for user accounts, roles, and audit logging in VolunteerConnect."""

import json
import random
import time

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import OperationalError, models


class User(AbstractUser):
    """Custom user model supporting VolunteerConnect's four coordination roles."""

    ROLE_VOLUNTEER = 'VOLUNTEER'
    ROLE_ORGANIZER = 'ORGANIZER'
    ROLE_ZONE_LEAD = 'ZONE_LEAD'
    ROLE_ADMIN = 'ADMIN'

    ROLE_CHOICES = [
        (ROLE_VOLUNTEER, 'Volunteer'),
        (ROLE_ORGANIZER, 'Organizer'),
        (ROLE_ZONE_LEAD, 'Zone Lead'),
        (ROLE_ADMIN, 'Administrator'),
    ]

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default=ROLE_VOLUNTEER,
        db_index=True,
    )
    phone = models.CharField(max_length=20, blank=True)
    skills = models.CharField(
        max_length=255,
        blank=True,
        help_text='Optional skills or areas of interest (e.g., First Aid, Logistics).',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['id']

    def save(self, *args, **kwargs):
        # Ensure Django superusers always hold the Administrator role.
        if self.is_superuser:
            self.role = self.ROLE_ADMIN
        super().save(*args, **kwargs)

    @property
    def is_volunteer(self):
        return self.role == self.ROLE_VOLUNTEER

    @property
    def is_organizer(self):
        return self.role == self.ROLE_ORGANIZER

    @property
    def is_zone_lead(self):
        return self.role == self.ROLE_ZONE_LEAD

    @property
    def is_admin_role(self):
        return self.role == self.ROLE_ADMIN or self.is_superuser

    @property
    def display_name(self):
        full = self.get_full_name().strip()
        return full if full else self.username

    def get_role_dashboard_url_name(self):
        """Return the named URL for this user's dedicated role dashboard."""
        mapping = {
            self.ROLE_VOLUNTEER: 'accounts:dashboard_volunteer',
            self.ROLE_ORGANIZER: 'accounts:dashboard_organizer',
            self.ROLE_ZONE_LEAD: 'accounts:dashboard_zone_lead',
            self.ROLE_ADMIN: 'accounts:dashboard_admin',
        }
        if self.is_superuser:
            return 'accounts:dashboard_admin'
        return mapping.get(self.role, 'accounts:dashboard_main')

    def __str__(self):
        return f'{self.username} ({self.get_role_display()})'


class AuditLog(models.Model):
    """Immutable audit trail recording accepted and rejected system state changes."""

    RESULT_ACCEPTED = 'ACCEPTED'
    RESULT_REJECTED = 'REJECTED'

    RESULT_CHOICES = [
        (RESULT_ACCEPTED, 'Accepted'),
        (RESULT_REJECTED, 'Rejected'),
    ]

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_logs',
    )
    actor_username = models.CharField(max_length=150, blank=True)
    action_type = models.CharField(max_length=80, db_index=True)
    target_model = models.CharField(max_length=80, blank=True)
    target_id = models.CharField(max_length=64, blank=True)
    old_state = models.TextField(blank=True)
    new_state = models.TextField(blank=True)
    result = models.CharField(
        max_length=20,
        choices=RESULT_CHOICES,
        default=RESULT_ACCEPTED,
        db_index=True,
    )
    details = models.TextField(blank=True)
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-timestamp', '-id']

    def __str__(self):
        who = self.actor_username or 'System'
        return f'[{self.result}] {self.action_type} by {who}'


def _serialize_state(value):
    """Convert dicts/lists to readable JSON text while preserving plain strings."""
    if value is None or value == '':
        return ''
    if isinstance(value, (dict, list)):
        return json.dumps(value, default=str, sort_keys=True)
    return str(value)


def log_audit(
    *,
    actor=None,
    action_type,
    target_model='',
    target_id='',
    old_state='',
    new_state='',
    result=AuditLog.RESULT_ACCEPTED,
    details='',
):
    """Create an AuditLog entry safely for important state transitions."""
    actor_user = actor if getattr(actor, 'is_authenticated', False) else None
    username = actor_user.username if actor_user else 'Anonymous'
    for attempt in range(8):
        try:
            return AuditLog.objects.create(
                actor=actor_user,
                actor_username=username,
                action_type=action_type,
                target_model=target_model,
                target_id=str(target_id) if target_id != '' else '',
                old_state=_serialize_state(old_state),
                new_state=_serialize_state(new_state),
                result=result,
                details=details,
            )
        except OperationalError as exc:
            if 'locked' in str(exc).lower() and attempt < 7:
                time.sleep(0.02 + random.uniform(0.01, 0.06))
                continue
            raise
