"""Management command to populate realistic sample demonstration data."""

from datetime import date, time, timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import AuditLog, User, log_audit
from announcements.models import Announcement
from attendance.models import Attendance
from events.models import Event, Shift, Zone
from volunteers.models import Signup


class Command(BaseCommand):
    help = 'Seed VolunteerConnect with sample users, zones, events, shifts, signups, attendance, and announcements.'

    def handle(self, *args, **options):
        today = timezone.localdate()

        # 1. Demo users across all 4 roles
        demo_users = [
            ('admin_demo', 'Admin', 'User', 'admin@volunteerconnect.org', User.ROLE_ADMIN, True, True),
            ('organizer_demo', 'Olivia', 'Organizer', 'organizer@volunteerconnect.org', User.ROLE_ORGANIZER, False, False),
            ('lead_north', 'Noah', 'ZoneLead', 'noah@volunteerconnect.org', User.ROLE_ZONE_LEAD, False, False),
            ('lead_south', 'Maya', 'ZoneLead', 'maya@volunteerconnect.org', User.ROLE_ZONE_LEAD, False, False),
            ('vol_alice', 'Alice', 'Johnson', 'alice@volunteerconnect.org', User.ROLE_VOLUNTEER, False, False),
            ('vol_bob', 'Bob', 'Martinez', 'bob@volunteerconnect.org', User.ROLE_VOLUNTEER, False, False),
            ('vol_carol', 'Carol', 'Chen', 'carol@volunteerconnect.org', User.ROLE_VOLUNTEER, False, False),
            ('vol_david', 'David', 'Patel', 'david@volunteerconnect.org', User.ROLE_VOLUNTEER, False, False),
            ('vol_emma', 'Emma', 'Wright', 'emma@volunteerconnect.org', User.ROLE_VOLUNTEER, False, False),
            ('vol_frank', 'Frank', 'Kim', 'frank@volunteerconnect.org', User.ROLE_VOLUNTEER, False, False),
        ]

        users = {}
        for username, first, last, email, role, is_staff, is_super in demo_users:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    'first_name': first,
                    'last_name': last,
                    'email': email,
                    'role': role,
                    'is_staff': is_staff,
                    'is_superuser': is_super,
                    'phone': '+1 555-0199',
                    'skills': 'First Aid, Event Setup, Community Outreach',
                },
            )
            if created:
                user.set_password('DemoPass123!')
                user.save()
            users[username] = user

        # 2. Operational Zones
        zone_north, _ = Zone.objects.get_or_create(
            code='ZN-NORTH',
            defaults={
                'name': 'North Community Zone',
                'location_area': 'Riverside Park & North District',
                'description': 'Covers parks, riverfront trails, and northern community halls.',
                'lead': users['lead_north'],
            },
        )
        zone_south, _ = Zone.objects.get_or_create(
            code='ZN-SOUTH',
            defaults={
                'name': 'South Metro Zone',
                'location_area': 'Central Plaza & South Food Bank',
                'description': 'Covers downtown shelters, food distribution hubs, and metro plazas.',
                'lead': users['lead_south'],
            },
        )
        zone_east, _ = Zone.objects.get_or_create(
            code='ZN-EAST',
            defaults={
                'name': 'East Greenbelt Zone',
                'location_area': 'Botanical Trail & East Schools',
                'description': 'Covers community gardens, tree planting drives, and youth centers.',
                'lead': users['lead_north'],
            },
        )

        # 3. Events
        ev_cleanup, _ = Event.objects.get_or_create(
            title='Riverside Community Cleanup',
            defaults={
                'description': 'Join neighbors to restore riverbanks, sort recyclables, and beautify walking trails.',
                'location': 'Riverside Park Main Gate',
                'zone': zone_north,
                'start_date': today + timedelta(days=2),
                'end_date': today + timedelta(days=3),
                'status': Event.STATUS_UPCOMING,
                'created_by': users['organizer_demo'],
            },
        )
        ev_food, _ = Event.objects.get_or_create(
            title='Weekend Harvest Food Drive',
            defaults={
                'description': 'Sort fresh produce, pack family meal boxes, and assist curbside distribution.',
                'location': 'South Metro Community Hub',
                'zone': zone_south,
                'start_date': today + timedelta(days=4),
                'end_date': today + timedelta(days=5),
                'status': Event.STATUS_UPCOMING,
                'created_by': users['organizer_demo'],
            },
        )
        ev_garden, _ = Event.objects.get_or_create(
            title='Eastside Tree & Garden Planting',
            defaults={
                'description': 'Plant native saplings and build raised vegetable beds for neighborhood schools.',
                'location': 'Eastside Botanical Commons',
                'zone': zone_east,
                'start_date': today + timedelta(days=7),
                'end_date': today + timedelta(days=7),
                'status': Event.STATUS_UPCOMING,
                'created_by': users['organizer_demo'],
            },
        )
        ev_past, _ = Event.objects.get_or_create(
            title='Neighborhood Health & Wellness Fair',
            defaults={
                'description': 'Completed outreach fair providing check-in support and wellness pamphlets.',
                'location': 'Central Civic Auditorium',
                'zone': zone_south,
                'start_date': today - timedelta(days=5),
                'end_date': today - timedelta(days=5),
                'status': Event.STATUS_COMPLETED,
                'created_by': users['organizer_demo'],
            },
        )

        # 4. Shifts (Open, Full, Completed)
        shift_specs = [
            ('Check-In & Supply Booth', ev_cleanup, zone_north, today + timedelta(days=2), time(8, 30), time(11, 30), 4, Shift.STATUS_OPEN),
            ('Riverbank Trail Sweep', ev_cleanup, zone_north, today + timedelta(days=2), time(12, 0), time(15, 0), 5, Shift.STATUS_OPEN),
            ('Recycling Sorting Station', ev_cleanup, zone_north, today + timedelta(days=3), time(9, 0), time(12, 0), 2, Shift.STATUS_OPEN),
            ('Produce Inspection Team', ev_food, zone_south, today + timedelta(days=4), time(9, 0), time(12, 0), 4, Shift.STATUS_OPEN),
            ('Meal Box Packing Line', ev_food, zone_south, today + timedelta(days=4), time(13, 0), time(16, 0), 6, Shift.STATUS_OPEN),
            ('Curbside Distribution Crew', ev_food, zone_south, today + timedelta(days=5), time(10, 0), time(13, 0), 4, Shift.STATUS_OPEN),
            ('Sapling Planting Squad', ev_garden, zone_east, today + timedelta(days=7), time(8, 0), time(11, 0), 5, Shift.STATUS_OPEN),
            ('Garden Bed Carpentry', ev_garden, zone_east, today + timedelta(days=7), time(11, 30), time(14, 30), 3, Shift.STATUS_OPEN),
            ('Health Fair Welcome Desk', ev_past, zone_south, today - timedelta(days=5), time(9, 0), time(12, 0), 3, Shift.STATUS_COMPLETED),
            ('Health Fair Exit Survey', ev_past, zone_south, today - timedelta(days=5), time(13, 0), time(16, 0), 3, Shift.STATUS_COMPLETED),
        ]

        shifts = []
        for title, ev, zn, s_date, s_time, e_time, cap, st in shift_specs:
            sh, _ = Shift.objects.get_or_create(
                event=ev,
                title=title,
                date=s_date,
                defaults={
                    'zone': zn,
                    'start_time': s_time,
                    'end_time': e_time,
                    'capacity': cap,
                    'status': st,
                    'description': f'Coordinate {title.lower()} at {ev.location}.',
                    'created_by': users['organizer_demo'],
                },
            )
            shifts.append(sh)

        # 5. Non-overlapping Signups & Attendance records (16+ records)
        signup_pairs = [
            ('vol_alice', shifts[0], Attendance.STATUS_PENDING),
            ('vol_alice', shifts[1], Attendance.STATUS_PENDING),
            ('vol_alice', shifts[3], Attendance.STATUS_PENDING),
            ('vol_alice', shifts[8], Attendance.STATUS_PRESENT),
            ('vol_bob', shifts[0], Attendance.STATUS_PENDING),
            ('vol_bob', shifts[2], Attendance.STATUS_PENDING),
            ('vol_bob', shifts[4], Attendance.STATUS_PENDING),
            ('vol_bob', shifts[8], Attendance.STATUS_PRESENT),
            ('vol_carol', shifts[2], Attendance.STATUS_PENDING),
            ('vol_carol', shifts[3], Attendance.STATUS_PENDING),
            ('vol_carol', shifts[6], Attendance.STATUS_PENDING),
            ('vol_carol', shifts[9], Attendance.STATUS_ABSENT),
            ('vol_david', shifts[4], Attendance.STATUS_PENDING),
            ('vol_david', shifts[5], Attendance.STATUS_PENDING),
            ('vol_david', shifts[9], Attendance.STATUS_PRESENT),
            ('vol_emma', shifts[6], Attendance.STATUS_PENDING),
            ('vol_frank', shifts[7], Attendance.STATUS_PENDING),
        ]

        for uname, sh, att_status in signup_pairs:
            vol = users[uname]
            signup, created = Signup.objects.get_or_create(
                volunteer=vol,
                shift=sh,
                status=Signup.STATUS_CONFIRMED,
            )
            if created:
                Attendance.objects.create(
                    signup=signup,
                    shift=sh,
                    volunteer=vol,
                    status=att_status,
                    marked_by=users['lead_south'] if att_status != Attendance.STATUS_PENDING else None,
                    marked_at=timezone.now() if att_status != Attendance.STATUS_PENDING else None,
                )
            sh.sync_status(save=True)

        # 6. Announcements
        Announcement.objects.get_or_create(
            title='Check-In Opens 15 Minutes Early at Riverside Park',
            defaults={
                'message': 'Please arrive 15 minutes before your morning shift to pick up gloves, vests, and zone badges.',
                'priority': Announcement.PRIORITY_IMPORTANT,
                'event': ev_cleanup,
                'zone': zone_north,
                'created_by': users['organizer_demo'],
            },
        )
        Announcement.objects.get_or_create(
            title='South Metro Food Drive Cold Storage Reminder',
            defaults={
                'message': 'Volunteers assigned to Produce Inspection should bring a light jacket for the cold-storage prep area.',
                'priority': Announcement.PRIORITY_INFO,
                'event': ev_food,
                'zone': zone_south,
                'created_by': users['organizer_demo'],
            },
        )
        Announcement.objects.get_or_create(
            title='Weather Advisory: Hydrate & Bring Sun Protection',
            defaults={
                'message': 'Sunny skies expected this weekend. Water refill stations will be placed at every Zone Lead tent.',
                'priority': Announcement.PRIORITY_URGENT,
                'created_by': users['admin_demo'],
            },
        )

        # 7. Seed baseline AuditLog entries if none exist yet
        if AuditLog.objects.count() == 0:
            log_audit(
                actor=users['admin_demo'],
                action_type='SYSTEM_SEEDED',
                target_model='Database',
                target_id='demo',
                old_state='',
                new_state={'zones': 3, 'events': 4, 'shifts': len(shifts)},
                result=AuditLog.RESULT_ACCEPTED,
                details='Populated initial VolunteerConnect demonstration dataset.',
            )
            log_audit(
                actor=users['organizer_demo'],
                action_type='EVENT_CREATED',
                target_model='Event',
                target_id=ev_cleanup.id,
                old_state='',
                new_state={'title': ev_cleanup.title, 'status': ev_cleanup.status},
                result=AuditLog.RESULT_ACCEPTED,
                details='Created Riverside Community Cleanup event.',
            )
            log_audit(
                actor=users['lead_south'],
                action_type='ATTENDANCE_MARKED',
                target_model='Shift',
                target_id=shifts[8].id,
                old_state={'status': 'PENDING'},
                new_state={'status': 'PRESENT'},
                result=AuditLog.RESULT_ACCEPTED,
                details='Recorded attendance for Neighborhood Health & Wellness Fair.',
            )

        self.stdout.write(self.style.SUCCESS('VolunteerConnect demo data seeded successfully!'))
