"""Models for tracking volunteer attendance on confirmed shifts."""

from django.conf import settings
from django.db import models


class Attendance(models.Model):
    """Attendance record linked one-to-one with a confirmed volunteer signup."""

    STATUS_PENDING = 'PENDING'
    STATUS_PRESENT = 'PRESENT'
    STATUS_ABSENT = 'ABSENT'

    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_PRESENT, 'Present'),
        (STATUS_ABSENT, 'Absent'),
    ]

    signup = models.OneToOneField(
        'volunteers.Signup',
        on_delete=models.CASCADE,
        related_name='attendance',
    )
    shift = models.ForeignKey(
        'events.Shift',
        on_delete=models.CASCADE,
        related_name='attendance_records',
    )
    volunteer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='attendance_records',
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
        db_index=True,
    )
    marked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='marked_attendance_records',
    )
    marked_at = models.DateTimeField(null=True, blank=True)
    notes = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['shift__date', 'shift__start_time', 'id']

    def __str__(self):
        return f'{self.volunteer.username} | {self.shift.title}: {self.status}'
