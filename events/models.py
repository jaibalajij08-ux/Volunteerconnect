"""Models for community Zones, Events, and volunteer Shifts."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models


class Zone(models.Model):
    """Operational zone supervised by a Zone Lead."""

    name = models.CharField(max_length=120, unique=True)
    code = models.CharField(
        max_length=20,
        unique=True,
        help_text='Short predictable zone identifier, e.g. ZN-NORTH.',
    )
    description = models.TextField(blank=True)
    location_area = models.CharField(max_length=200, blank=True)
    lead = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='managed_zones',
        limit_choices_to={'role': 'ZONE_LEAD'},
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f'{self.name} ({self.code})'


class Event(models.Model):
    """Community event that contains scheduled volunteer shifts."""

    STATUS_UPCOMING = 'UPCOMING'
    STATUS_ONGOING = 'ONGOING'
    STATUS_COMPLETED = 'COMPLETED'
    STATUS_CANCELLED = 'CANCELLED'

    STATUS_CHOICES = [
        (STATUS_UPCOMING, 'Upcoming'),
        (STATUS_ONGOING, 'Ongoing'),
        (STATUS_COMPLETED, 'Completed'),
        (STATUS_CANCELLED, 'Cancelled'),
    ]

    title = models.CharField(max_length=200)
    description = models.TextField()
    location = models.CharField(max_length=200)
    zone = models.ForeignKey(
        Zone,
        on_delete=models.PROTECT,
        related_name='events',
    )
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_UPCOMING,
        db_index=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_events',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['start_date', 'id']

    def clean(self):
        super().clean()
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({'end_date': 'End date cannot be earlier than start date.'})

    def __str__(self):
        return f'{self.title} ({self.start_date})'


class Shift(models.Model):
    """Scheduled time-bound volunteer shift tied to an Event and Zone."""

    STATUS_OPEN = 'OPEN'
    STATUS_FULL = 'FULL'
    STATUS_COMPLETED = 'COMPLETED'
    STATUS_CANCELLED = 'CANCELLED'

    STATUS_CHOICES = [
        (STATUS_OPEN, 'Open'),
        (STATUS_FULL, 'Full'),
        (STATUS_COMPLETED, 'Completed'),
        (STATUS_CANCELLED, 'Cancelled'),
    ]

    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name='shifts',
    )
    zone = models.ForeignKey(
        Zone,
        on_delete=models.PROTECT,
        related_name='shifts',
    )
    title = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    date = models.DateField(db_index=True)
    start_time = models.TimeField()
    end_time = models.TimeField()
    capacity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_OPEN,
        db_index=True,
    )
    # Incremented atomically during registration/cancellation so SQLite and PostgreSQL
    # both serialize concurrent capacity checks cleanly.
    version = models.PositiveIntegerField(default=0)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_shifts',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['date', 'start_time', 'id']

    def clean(self):
        super().clean()
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValidationError({'end_time': 'End time must be after start time.'})
        if self.pk and self.capacity is not None:
            active_count = self.signups.filter(status='CONFIRMED').count()
            if self.capacity < active_count:
                raise ValidationError(
                    {
                        'capacity': (
                            f'Capacity ({self.capacity}) cannot be lower than currently '
                            f'confirmed volunteers ({active_count}).'
                        )
                    }
                )

    @property
    def confirmed_count(self):
        if hasattr(self, '_confirmed_count'):
            return self._confirmed_count
        return self.signups.filter(status='CONFIRMED').count()

    @property
    def available_vacancies(self):
        if self.status in (self.STATUS_COMPLETED, self.STATUS_CANCELLED):
            return 0
        return max(0, self.capacity - self.confirmed_count)

    @property
    def is_full(self):
        return self.confirmed_count >= self.capacity

    def sync_status(self, save=True):
        """Keep OPEN/FULL status aligned with confirmed signup count."""
        if self.status in (self.STATUS_COMPLETED, self.STATUS_CANCELLED):
            return self.status
        new_status = self.STATUS_FULL if self.signups.filter(status='CONFIRMED').count() >= self.capacity else self.STATUS_OPEN
        if self.status != new_status:
            self.status = new_status
            if save:
                self.save(update_fields=['status', 'updated_at'])
        return self.status

    def __str__(self):
        return f'{self.title} - {self.event.title} ({self.date} {self.start_time:%H:%M}-{self.end_time:%H:%M})'
