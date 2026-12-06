"""Automated tests for attendance tracking and Zone Lead permissions."""

from datetime import time, timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import AuditLog, User
from events.models import Event, Shift, Zone
from volunteers.services import register_volunteer_for_shift

from .models import Attendance


class AttendanceTests(TestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(username='a_org', password='Password123!', role=User.ROLE_ORGANIZER)
        self.lead_north = User.objects.create_user(username='a_lead_n', password='Password123!', role=User.ROLE_ZONE_LEAD)
        self.lead_south = User.objects.create_user(username='a_lead_s', password='Password123!', role=User.ROLE_ZONE_LEAD)
        self.volunteer = User.objects.create_user(username='a_vol', password='Password123!', role=User.ROLE_VOLUNTEER)

        self.zone_north = Zone.objects.create(name='North Sector', code='ZN-AN', lead=self.lead_north)
        self.zone_south = Zone.objects.create(name='South Sector', code='ZN-AS', lead=self.lead_south)

        day = timezone.localdate() + timedelta(days=1)
        self.event = Event.objects.create(
            title='Attendance Event',
            description='Check-in testing',
            location='North Gate',
            zone=self.zone_north,
            start_date=day,
            end_date=day,
            created_by=self.organizer,
        )
        self.shift = Shift.objects.create(
            event=self.event,
            zone=self.zone_north,
            title='North Check-In',
            date=day,
            start_time=time(9, 0),
            end_time=time(12, 0),
            capacity=3,
            created_by=self.organizer,
        )
        ok, _, self.signup = register_volunteer_for_shift(self.volunteer, self.shift.id)
        self.assertTrue(ok)
        self.attendance = Attendance.objects.get(signup=self.signup)

    def test_assigned_zone_lead_can_mark_attendance_and_logs_audit(self):
        self.client.force_login(self.lead_north)
        resp = self.client.post(
            reverse('attendance:mark_attendance', args=[self.attendance.id]),
            {'status': Attendance.STATUS_PRESENT, 'notes': 'Arrived on time'},
        )
        self.assertRedirects(resp, reverse('attendance:attendance_list'))
        self.attendance.refresh_from_db()
        self.assertEqual(self.attendance.status, Attendance.STATUS_PRESENT)
        self.assertEqual(self.attendance.marked_by, self.lead_north)
        self.assertTrue(
            AuditLog.objects.filter(
                action_type='ATTENDANCE_MARKED',
                target_id=str(self.attendance.id),
                result=AuditLog.RESULT_ACCEPTED,
            ).exists()
        )

    def test_unassigned_zone_lead_and_volunteer_cannot_mark_attendance(self):
        self.client.force_login(self.lead_south)
        resp_other_lead = self.client.post(
            reverse('attendance:mark_attendance', args=[self.attendance.id]),
            {'status': Attendance.STATUS_ABSENT},
        )
        self.assertEqual(resp_other_lead.status_code, 403)
        self.assertTrue(
            AuditLog.objects.filter(action_type='ATTENDANCE_MARK_REJECTED', result=AuditLog.RESULT_REJECTED).exists()
        )

        self.client.force_login(self.volunteer)
        self.assertEqual(self.client.get(reverse('attendance:attendance_list')).status_code, 403)
        self.assertEqual(
            self.client.post(
                reverse('attendance:mark_attendance', args=[self.attendance.id]),
                {'status': Attendance.STATUS_PRESENT},
            ).status_code,
            403,
        )
