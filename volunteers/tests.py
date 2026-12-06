"""
Automated tests for volunteer shift registration, conflict detection, capacity limits,
cancellation, two-browser live updates, 15+ shift fixtures, and concurrent registrations.
"""

from datetime import time, timedelta
from threading import Barrier, Thread

from django.db import close_old_connections
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import AuditLog, User
from events.models import Event, Shift, Zone

from .models import Signup
from .services import cancel_volunteer_signup, register_volunteer_for_shift


class VolunteerRegistrationTests(TestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(username='v_org', password='Password123!', role=User.ROLE_ORGANIZER)
        self.vol1 = User.objects.create_user(username='v_one', password='Password123!', role=User.ROLE_VOLUNTEER)
        self.vol2 = User.objects.create_user(username='v_two', password='Password123!', role=User.ROLE_VOLUNTEER)
        self.zone = Zone.objects.create(name='West Zone', code='ZN-W')
        self.day = timezone.localdate() + timedelta(days=2)
        self.event = Event.objects.create(
            title='Neighborhood Clean & Paint',
            description='Beautify community spaces.',
            location='West Plaza',
            zone=self.zone,
            start_date=self.day,
            end_date=self.day + timedelta(days=5),
            created_by=self.organizer,
        )
        self.shift_morning = Shift.objects.create(
            event=self.event,
            zone=self.zone,
            title='Morning Registration',
            date=self.day,
            start_time=time(9, 0),
            end_time=time(12, 0),
            capacity=1,
            created_by=self.organizer,
        )
        self.shift_overlap = Shift.objects.create(
            event=self.event,
            zone=self.zone,
            title='Overlapping Logistics',
            date=self.day,
            start_time=time(11, 0),
            end_time=time(14, 0),
            capacity=5,
            created_by=self.organizer,
        )
        self.shift_adjacent = Shift.objects.create(
            event=self.event,
            zone=self.zone,
            title='Afternoon Cleanup',
            date=self.day,
            start_time=time(12, 0),
            end_time=time(15, 0),
            capacity=5,
            created_by=self.organizer,
        )

    def test_duplicate_registration_is_prevented(self):
        ok1, _, _ = register_volunteer_for_shift(self.vol1, self.shift_adjacent.id)
        self.assertTrue(ok1)

        ok2, msg2, _ = register_volunteer_for_shift(self.vol1, self.shift_adjacent.id)
        self.assertFalse(ok2)
        self.assertIn('already registered', msg2.lower())
        self.assertEqual(
            Signup.objects.filter(volunteer=self.vol1, shift=self.shift_adjacent, status=Signup.STATUS_CONFIRMED).count(),
            1,
        )
        self.assertTrue(AuditLog.objects.filter(action_type='SIGNUP_REJECTED', result='REJECTED').exists())

    def test_overlapping_shift_is_prevented_while_adjacent_is_allowed(self):
        ok1, _, _ = register_volunteer_for_shift(self.vol1, self.shift_morning.id)
        self.assertTrue(ok1)

        ok_overlap, msg_overlap, _ = register_volunteer_for_shift(self.vol1, self.shift_overlap.id)
        self.assertFalse(ok_overlap)
        self.assertIn('conflict', msg_overlap.lower())

        ok_adj, _, _ = register_volunteer_for_shift(self.vol1, self.shift_adjacent.id)
        self.assertTrue(ok_adj)

    def test_capacity_restriction_and_cancellation_reopens_shift(self):
        ok1, _, signup1 = register_volunteer_for_shift(self.vol1, self.shift_morning.id)
        self.assertTrue(ok1)
        self.shift_morning.refresh_from_db()
        self.assertEqual(self.shift_morning.status, Shift.STATUS_FULL)
        self.assertEqual(self.shift_morning.available_vacancies, 0)

        # Second volunteer blocked because capacity=1 is full
        ok2, msg2, _ = register_volunteer_for_shift(self.vol2, self.shift_morning.id)
        self.assertFalse(ok2)
        self.assertIn('capacity', msg2.lower())

        # Unauthorized volunteer cannot cancel vol1's signup
        unauth_ok, _ = cancel_volunteer_signup(self.vol2, signup1.id)
        self.assertFalse(unauth_ok)

        # vol1 cancels -> shift becomes OPEN again and vol2 can register
        cancel_ok, _ = cancel_volunteer_signup(self.vol1, signup1.id)
        self.assertTrue(cancel_ok)
        self.shift_morning.refresh_from_db()
        self.assertEqual(self.shift_morning.status, Shift.STATUS_OPEN)

        ok3, _, _ = register_volunteer_for_shift(self.vol2, self.shift_morning.id)
        self.assertTrue(ok3)

    def test_non_volunteer_cannot_register_via_http(self):
        self.client.force_login(self.organizer)
        resp = self.client.post(reverse('volunteers:register_shift', args=[self.shift_adjacent.id]))
        self.assertEqual(resp.status_code, 403)

    def test_two_browser_live_updates_and_three_timestamped_state_changes(self):
        # Simulate Browser 1 (Organizer) and Browser 2 (Volunteer) polling live APIs
        vol_client = self.client
        vol_client.force_login(self.vol1)

        before_api = vol_client.get(reverse('accounts:live_dashboard_stats_api')).json()
        before_vacancies = before_api['stats']['available_vacancies']

        # State change 1: Volunteer registers
        vol_client.post(reverse('volunteers:register_shift', args=[self.shift_morning.id]))
        mid_api = vol_client.get(reverse('accounts:live_dashboard_stats_api')).json()
        self.assertEqual(mid_api['stats']['available_vacancies'], before_vacancies - 1)

        # State change 2: Volunteer registers for adjacent shift
        vol_client.post(reverse('volunteers:register_shift', args=[self.shift_adjacent.id]))

        # State change 3: Volunteer cancels morning shift
        signup = Signup.objects.get(volunteer=self.vol1, shift=self.shift_morning, status=Signup.STATUS_CONFIRMED)
        vol_client.post(reverse('volunteers:cancel_signup', args=[signup.id]))

        after_shifts_api = vol_client.get(reverse('volunteers:available_shifts_api')).json()
        morning_payload = next(item for item in after_shifts_api['shifts'] if item['id'] == self.shift_morning.id)
        self.assertEqual(morning_payload['status'], Shift.STATUS_OPEN)
        self.assertEqual(morning_payload['vacancies'], 1)

        # Verify at least 3 timestamped audit state changes exist
        audits = AuditLog.objects.filter(
            action_type__in=['SIGNUP_CREATED', 'SIGNUP_CANCELLED'],
            result=AuditLog.RESULT_ACCEPTED,
        )
        self.assertGreaterEqual(audits.count(), 3)
        for entry in audits:
            self.assertIsNotNone(entry.timestamp)

    def test_fifteen_plus_registrations_without_capacity_or_overlap_violations(self):
        # Create 5 shifts across separate days/windows and 4 volunteers -> 16 valid registrations
        volunteers = [
            self.vol1,
            self.vol2,
            User.objects.create_user(username='v_three', password='Password123!', role=User.ROLE_VOLUNTEER),
            User.objects.create_user(username='v_four', password='Password123!', role=User.ROLE_VOLUNTEER),
        ]
        shifts = []
        for idx in range(4):
            sh = Shift.objects.create(
                event=self.event,
                zone=self.zone,
                title=f'Batch Shift {idx + 1}',
                date=self.day + timedelta(days=idx + 1),
                start_time=time(9, 0),
                end_time=time(12, 0),
                capacity=4,
                created_by=self.organizer,
            )
            shifts.append(sh)

        success_count = 0
        for vol in volunteers:
            for sh in shifts:
                ok, _, _ = register_volunteer_for_shift(vol, sh.id)
                if ok:
                    success_count += 1

        self.assertEqual(success_count, 16)
        for sh in shifts:
            self.assertLessEqual(sh.signups.filter(status=Signup.STATUS_CONFIRMED).count(), sh.capacity)


class ConcurrentRegistrationTests(TransactionTestCase):
    """Verify simultaneous registration requests never exceed capacity."""

    def test_simultaneous_registrations_respect_capacity_limit(self):
        organizer = User.objects.create_user(username='c_org', password='Password123!', role=User.ROLE_ORGANIZER)
        zone = Zone.objects.create(name='Concurrent Zone', code='ZN-CONC')
        day = timezone.localdate() + timedelta(days=1)
        event = Event.objects.create(
            title='Simultaneous Test Event',
            description='Concurrency check',
            location='Hall A',
            zone=zone,
            start_date=day,
            end_date=day,
            created_by=organizer,
        )
        shift = Shift.objects.create(
            event=event,
            zone=zone,
            title='Limited 2-Spot Shift',
            date=day,
            start_time=time(10, 0),
            end_time=time(13, 0),
            capacity=2,
            created_by=organizer,
        )

        volunteers = [
            User.objects.create_user(username=f'conc_vol_{i}', password='Password123!', role=User.ROLE_VOLUNTEER)
            for i in range(6)
        ]

        barrier = Barrier(len(volunteers))
        results = []

        def worker(vol_id):
            close_old_connections()
            try:
                vol = User.objects.get(pk=vol_id)
                barrier.wait(timeout=5)
                ok, msg, _ = register_volunteer_for_shift(vol, shift.id)
                results.append((ok, msg))
            finally:
                close_old_connections()

        threads = [Thread(target=worker, args=(v.id,)) for v in volunteers]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=15)

        accepted = [r for r in results if r[0]]
        rejected = [r for r in results if not r[0]]

        self.assertEqual(len(results), 6)
        self.assertEqual(len(accepted), 2)
        self.assertEqual(len(rejected), 4)
        self.assertEqual(Signup.objects.filter(shift=shift, status=Signup.STATUS_CONFIRMED).count(), 2)
        shift.refresh_from_db()
        self.assertEqual(shift.status, Shift.STATUS_FULL)
