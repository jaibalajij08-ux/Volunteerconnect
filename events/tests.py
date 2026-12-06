"""Automated tests for Zone, Event, and Shift creation and permissions."""

from datetime import time, timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import AuditLog, User

from .models import Event, Shift, Zone


class EventsAndShiftsTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(username='ev_admin', password='Password123!', role=User.ROLE_ADMIN)
        self.organizer = User.objects.create_user(username='ev_org', password='Password123!', role=User.ROLE_ORGANIZER)
        self.volunteer = User.objects.create_user(username='ev_vol', password='Password123!', role=User.ROLE_VOLUNTEER)
        self.zone = Zone.objects.create(name='Central Zone', code='ZN-CTR')

    def test_organizer_can_create_edit_and_delete_event(self):
        self.client.force_login(self.organizer)
        today = timezone.localdate()

        create_resp = self.client.post(
            reverse('events:event_create'),
            {
                'title': 'Food Pantry Setup',
                'zone': self.zone.id,
                'location': 'Civic Center',
                'start_date': today + timedelta(days=3),
                'end_date': today + timedelta(days=4),
                'status': Event.STATUS_UPCOMING,
                'description': 'Organize donations.',
            },
        )
        event = Event.objects.get(title='Food Pantry Setup')
        self.assertRedirects(create_resp, reverse('events:event_detail', args=[event.id]))
        self.assertTrue(AuditLog.objects.filter(action_type='EVENT_CREATED', target_id=str(event.id)).exists())

        edit_resp = self.client.post(
            reverse('events:event_edit', args=[event.id]),
            {
                'title': 'Food Pantry Setup Updated',
                'zone': self.zone.id,
                'location': 'Main Hall',
                'start_date': today + timedelta(days=3),
                'end_date': today + timedelta(days=4),
                'status': Event.STATUS_ONGOING,
                'description': 'Updated description.',
            },
        )
        self.assertRedirects(edit_resp, reverse('events:event_detail', args=[event.id]))
        event.refresh_from_db()
        self.assertEqual(event.title, 'Food Pantry Setup Updated')

        del_resp = self.client.post(reverse('events:event_delete', args=[event.id]))
        self.assertRedirects(del_resp, reverse('events:event_list'))
        self.assertFalse(Event.objects.filter(pk=event.id).exists())

    def test_volunteer_cannot_create_event_or_shift(self):
        self.client.force_login(self.volunteer)
        self.assertEqual(self.client.get(reverse('events:event_create')).status_code, 403)
        self.assertEqual(self.client.get(reverse('events:shift_create')).status_code, 403)

    def test_shift_creation_and_time_validation(self):
        today = timezone.localdate()
        event = Event.objects.create(
            title='Tree Planting',
            description='Plant 100 trees.',
            location='East Trail',
            zone=self.zone,
            start_date=today + timedelta(days=2),
            end_date=today + timedelta(days=2),
            created_by=self.organizer,
        )
        self.client.force_login(self.organizer)

        # Invalid time range (end_time <= start_time)
        bad_resp = self.client.post(
            reverse('events:shift_create'),
            {
                'event': event.id,
                'zone': self.zone.id,
                'title': 'Invalid Shift',
                'date': today + timedelta(days=2),
                'start_time': '14:00',
                'end_time': '12:00',
                'capacity': 5,
                'status': Shift.STATUS_OPEN,
                'description': 'Test',
            },
        )
        self.assertEqual(bad_resp.status_code, 200)
        self.assertFalse(Shift.objects.filter(title='Invalid Shift').exists())

        good_resp = self.client.post(
            reverse('events:shift_create'),
            {
                'event': event.id,
                'zone': self.zone.id,
                'title': 'Sapling Team',
                'date': today + timedelta(days=2),
                'start_time': '09:00',
                'end_time': '12:00',
                'capacity': 5,
                'status': Shift.STATUS_OPEN,
                'description': 'Plant saplings.',
            },
        )
        self.assertRedirects(good_resp, reverse('events:shift_manage'))
        shift = Shift.objects.get(title='Sapling Team')
        self.assertEqual(shift.capacity, 5)
        self.assertEqual(shift.available_vacancies, 5)
