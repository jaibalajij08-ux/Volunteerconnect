"""Models for volunteer shift registrations (signups)."""

from django.conf import settings
from django.db import models
from django.db.models import Q


class Signup(models.Model):
    """Tracks a volunteer's registration for a specific shift."""

    STATUS_CONFIRMED = 'CONFIRMED'
    STATUS_CANCELLED = 'CANCELLED'

    STATUS_CHOICES = [
        (STATUS_CONFIRMED, 'Confirmed'),
        (STATUS_CANCELLED, 'Cancelled'),
    ]

    volunteer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='shift_signups',
    )
    shift = models.ForeignKey(
        'events.Shift',
        on_delete=models.CASCADE,
        related_name='signups',
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_CONFIRMED,
        db_index=True,
    )
    notes = models.CharField(max_length=255, blank=True)
    registered_at = models.DateTimeField(auto_now_add=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-registered_at', '-id']
        constraints = [
            models.UniqueConstraint(
                fields=['volunteer', 'shift'],
                condition=Q(status='CONFIRMED'),
                name='unique_confirmed_volunteer_shift',
            ),
        ]

    @property
    def is_confirmed(self):
        return self.status == self.STATUS_CONFIRMED

    def __str__(self):
        return f'{self.volunteer.username} -> {self.shift.title} ({self.status})'
