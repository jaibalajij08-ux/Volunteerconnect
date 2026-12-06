"""Automated tests for authentication, role permissions, dashboards, and audit logs."""

from datetime import date, time, timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from events.models import Event, Shift, Zone

from .models import AuditLog, User


class AccountsAndAuthTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username='admin1', password='Password123!', role=User.ROLE_ADMIN, email='admin@test.org'
        )
        self.organizer = User.objects.create_user(
            username='org1', password='Password123!', role=User.ROLE_ORGANIZER, email='org@test.org'
        )
        self.zone_lead = User.objects.create_user(
            username='lead1', password='Password123!', role=User.ROLE_ZONE_LEAD, email='lead@test.org'
        )
        self.volunteer = User.objects.create_user(
            username='vol1', password='Password123!', role=User.ROLE_VOLUNTEER, email='vol@test.org'
        )
        self.zone = Zone.objects.create(name='North Zone', code='ZN-N', lead=self.zone_lead)
        self.event = Event.objects.create(
            title='Park Cleanup',
            description='Community park restoration.',
            location='North Park',
            zone=self.zone,
            start_date=timezone.localdate() + timedelta(days=1),
            end_date=timezone.localdate() + timedelta(days=1),
            created_by=self.organizer,
        )
        self.shift = Shift.objects.create(
            event=self.event,
            zone=self.zone,
            title='Morning Crew',
            date=timezone.localdate() + timedelta(days=1),
            start_time=time(9, 0),
            end_time=time(12, 0),
            capacity=3,
            created_by=self.organizer,
        )

    def test_public_registration_hashes_password_and_assigns_volunteer_role(self):
        response = self.client.post(
            reverse('accounts:register'),
            {
                'username': 'newvol',
                'first_name': 'New',
                'last_name': 'Volunteer',
                'email': 'newvol@example.org',
                'phone': '555-0101',
                'skills': 'Setup',
                'password1': 'StrongPass987!',
                'password2': 'StrongPass987!',
                'role': 'ADMIN',  # Attempted privilege escalation must be ignored
            },
        )
        self.assertRedirects(response, reverse('accounts:dashboard_volunteer'))
        created = User.objects.get(username='newvol')
        self.assertEqual(created.role, User.ROLE_VOLUNTEER)
        self.assertNotEqual(created.password, 'StrongPass987!')
        self.assertTrue(created.check_password('StrongPass987!'))
        self.assertTrue(
            AuditLog.objects.filter(action_type='USER_REGISTERED', target_id=str(created.id), result='ACCEPTED').exists()
        )

    def test_login_and_logout_flow_and_failed_login_audit(self):
        bad_resp = self.client.post(
            reverse('accounts:login'),
            {'username': 'vol1', 'password': 'WrongPassword'},
        )
        self.assertEqual(bad_resp.status_code, 200)
        self.assertTrue(
            AuditLog.objects.filter(action_type='USER_LOGIN', result=AuditLog.RESULT_REJECTED).exists()
        )

        ok_resp = self.client.post(
            reverse('accounts:login'),
            {'username': 'organizer_missing' if False else 'org1', 'password': 'Password123!'},
        )
        self.assertRedirects(ok_resp, reverse('accounts:dashboard_organizer'))

        logout_resp = self.client.post(reverse('accounts:logout'))
        self.assertRedirects(logout_resp, reverse('accounts:home'))

    def test_role_based_dashboard_permissions(self):
        self.client.force_login(self.volunteer)
        self.assertEqual(self.client.get(reverse('accounts:dashboard_main')).status_code, 200)
        self.assertEqual(self.client.get(reverse('accounts:dashboard_volunteer')).status_code, 200)
        self.assertEqual(self.client.get(reverse('accounts:dashboard_organizer')).status_code, 403)
        self.assertEqual(self.client.get(reverse('accounts:dashboard_zone_lead')).status_code, 403)
        self.assertEqual(self.client.get(reverse('accounts:dashboard_admin')).status_code, 403)
        self.assertEqual(self.client.get(reverse('accounts:audit_history')).status_code, 403)
        self.assertEqual(self.client.get(reverse('accounts:user_management')).status_code, 403)

        self.client.force_login(self.organizer)
        self.assertEqual(self.client.get(reverse('accounts:dashboard_organizer')).status_code, 200)
        self.assertEqual(self.client.get(reverse('accounts:dashboard_admin')).status_code, 403)

        self.client.force_login(self.zone_lead)
        self.assertEqual(self.client.get(reverse('accounts:dashboard_zone_lead')).status_code, 200)
        self.assertEqual(self.client.get(reverse('accounts:dashboard_organizer')).status_code, 403)

        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse('accounts:dashboard_admin')).status_code, 200)
        self.assertEqual(self.client.get(reverse('accounts:audit_history')).status_code, 200)

    def test_admin_can_assign_user_role_and_records_audit(self):
        self.client.force_login(self.admin)
        resp = self.client.post(
            reverse('accounts:update_user_role', args=[self.volunteer.id]),
            {'role': User.ROLE_ZONE_LEAD, 'is_active': 'on'},
        )
        self.assertRedirects(resp, reverse('accounts:user_management'))
        self.volunteer.refresh_from_db()
        self.assertEqual(self.volunteer.role, User.ROLE_ZONE_LEAD)
        audit = AuditLog.objects.filter(action_type='USER_ROLE_UPDATED', target_id=str(self.volunteer.id)).first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.result, AuditLog.RESULT_ACCEPTED)
        self.assertIn('VOLUNTEER', audit.old_state)
        self.assertIn('ZONE_LEAD', audit.new_state)

    def test_live_dashboard_api_returns_expected_stats(self):
        self.client.force_login(self.volunteer)
        resp = self.client.get(reverse('accounts:live_dashboard_stats_api'))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn('last_updated', data)
        self.assertEqual(data['stats']['total_volunteers'], 1)
        self.assertEqual(data['stats']['total_events'], 1)
        self.assertEqual(data['stats']['active_shifts'], 1)
        self.assertEqual(data['stats']['available_vacancies'], 3)

    def test_all_required_pages_render_for_authorized_roles(self):
        # Public pages
        for url_name in ('accounts:home', 'accounts:login', 'accounts:register'):
            self.assertEqual(self.client.get(reverse(url_name)).status_code, 200)

        # Volunteer pages
        self.client.force_login(self.volunteer)
        for url_name in (
            'accounts:dashboard_main',
            'accounts:dashboard_volunteer',
            'events:event_list',
            'volunteers:available_shifts',
            'volunteers:my_schedule',
            'announcements:announcement_list',
        ):
            self.assertEqual(self.client.get(reverse(url_name)).status_code, 200)

        # Organizer pages
        self.client.force_login(self.organizer)
        for url_name in (
            'accounts:dashboard_organizer',
            'events:event_create',
            'events:shift_manage',
            'events:shift_create',
            'events:zone_list',
        ):
            self.assertEqual(self.client.get(reverse(url_name)).status_code, 200)

        # Zone Lead pages
        self.client.force_login(self.zone_lead)
        for url_name in ('accounts:dashboard_zone_lead', 'attendance:attendance_list'):
            self.assertEqual(self.client.get(reverse(url_name)).status_code, 200)

        # Admin pages
        self.client.force_login(self.admin)
        for url_name in (
            'accounts:dashboard_admin',
            'accounts:user_management',
            'accounts:audit_history',
            'events:zone_create',
        ):
            self.assertEqual(self.client.get(reverse(url_name)).status_code, 200)
