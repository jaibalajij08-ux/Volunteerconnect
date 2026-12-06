"""Automated tests for announcements publishing and permissions."""

from django.test import TestCase
from django.urls import reverse

from accounts.models import AuditLog, User

from .models import Announcement


class AnnouncementTests(TestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(username='ann_org', password='Password123!', role=User.ROLE_ORGANIZER)
        self.volunteer = User.objects.create_user(username='ann_vol', password='Password123!', role=User.ROLE_VOLUNTEER)

    def test_organizer_can_publish_and_volunteer_can_view_only(self):
        self.client.force_login(self.organizer)
        resp = self.client.post(
            reverse('announcements:announcement_create'),
            {
                'title': 'Bring Water Bottles',
                'priority': Announcement.PRIORITY_IMPORTANT,
                'message': 'Refill stations will be open at Gate B.',
                'is_active': 'on',
            },
        )
        self.assertRedirects(resp, reverse('announcements:announcement_list'))
        self.assertTrue(Announcement.objects.filter(title='Bring Water Bottles').exists())
        self.assertTrue(AuditLog.objects.filter(action_type='ANNOUNCEMENT_PUBLISHED', result='ACCEPTED').exists())

        self.client.force_login(self.volunteer)
        view_resp = self.client.get(reverse('announcements:announcement_list'))
        self.assertEqual(view_resp.status_code, 200)
        self.assertContains(view_resp, 'Bring Water Bottles')

        # Volunteer cannot publish announcements
        forbid_resp = self.client.post(
            reverse('announcements:announcement_create'),
            {'title': 'Unauthorized', 'priority': Announcement.PRIORITY_INFO, 'message': 'Blocked'},
        )
        self.assertEqual(forbid_resp.status_code, 403)
