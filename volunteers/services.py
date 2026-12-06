"""
Transactional volunteer registration and cancellation services.

All business rules (duplicate prevention, overlap detection, capacity limits)
are enforced on the server inside database transactions with row-level locking.
"""

import random
import time

from django.db import IntegrityError, OperationalError, transaction
from django.db.models import F
from django.utils import timezone

from accounts.models import AuditLog, User, log_audit
from attendance.models import Attendance
from events.models import Event, Shift

from .models import Signup


class _SignupValidationError(Exception):
    """Internal exception used to roll back a rejected registration cleanly."""

    def __init__(self, message, reason_code):
        super().__init__(message)
        self.message = message
        self.reason_code = reason_code


def _lock_shift_and_register(volunteer, shift_id, notes=''):
    """Execute locked registration inside an atomic transaction."""
    with transaction.atomic():
        # Force an immediate write lock on SQLite and lock the row on PostgreSQL.
        updated_rows = Shift.objects.filter(pk=shift_id).update(version=F('version') + 1)
        if updated_rows == 0:
            raise _SignupValidationError('The selected shift does not exist.', 'SHIFT_NOT_FOUND')

        shift = Shift.objects.select_for_update().select_related('event', 'zone').get(pk=shift_id)

        if shift.status in (Shift.STATUS_COMPLETED, Shift.STATUS_CANCELLED) or shift.event.status == Event.STATUS_CANCELLED:
            raise _SignupValidationError('This shift is no longer open for registration.', 'SHIFT_CLOSED')

        if Signup.objects.filter(volunteer=volunteer, shift=shift, status=Signup.STATUS_CONFIRMED).exists():
            raise _SignupValidationError('You are already registered for this shift.', 'DUPLICATE_SIGNUP')

        overlapping = (
            Signup.objects.select_related('shift', 'shift__event')
            .filter(
                volunteer=volunteer,
                status=Signup.STATUS_CONFIRMED,
                shift__date=shift.date,
                shift__start_time__lt=shift.end_time,
                shift__end_time__gt=shift.start_time,
            )
            .exclude(shift=shift)
            .first()
        )
        if overlapping is not None:
            raise _SignupValidationError(
                f'Time conflict with "{overlapping.shift.title}" '
                f'({overlapping.shift.start_time:%H:%M}-{overlapping.shift.end_time:%H:%M}).',
                'OVERLAPPING_SHIFT',
            )

        confirmed_before = Signup.objects.filter(shift=shift, status=Signup.STATUS_CONFIRMED).count()
        if confirmed_before >= shift.capacity:
            shift.sync_status(save=True)
            raise _SignupValidationError('This shift has reached maximum volunteer capacity.', 'CAPACITY_FULL')

        old_shift_status = shift.status
        signup = Signup.objects.create(
            volunteer=volunteer,
            shift=shift,
            status=Signup.STATUS_CONFIRMED,
            notes=notes,
        )
        Attendance.objects.create(
            signup=signup,
            shift=shift,
            volunteer=volunteer,
            status=Attendance.STATUS_PENDING,
        )
        shift.sync_status(save=True)

        return signup, shift, confirmed_before, old_shift_status


def register_volunteer_for_shift(volunteer, shift_id, notes=''):
    """
    Safely register a volunteer for a shift.

    Returns (success: bool, message: str, signup: Signup | None).
    """
    if volunteer.role != User.ROLE_VOLUNTEER:
        msg = 'Only Volunteer accounts can register for shifts.'
        log_audit(
            actor=volunteer,
            action_type='SIGNUP_REJECTED',
            target_model='Shift',
            target_id=shift_id,
            old_state='',
            new_state={'role': volunteer.role, 'reason': 'INVALID_ROLE'},
            result=AuditLog.RESULT_REJECTED,
            details=msg,
        )
        return False, msg, None

    last_error = None
    for attempt in range(10):
        try:
            signup, shift, confirmed_before, old_shift_status = _lock_shift_and_register(
                volunteer, shift_id, notes=notes
            )
            log_audit(
                actor=volunteer,
                action_type='SIGNUP_CREATED',
                target_model='Signup',
                target_id=signup.id,
                old_state={
                    'shift_id': shift.id,
                    'confirmed_count': confirmed_before,
                    'shift_status': old_shift_status,
                },
                new_state={
                    'signup_id': signup.id,
                    'shift_id': shift.id,
                    'confirmed_count': confirmed_before + 1,
                    'shift_status': shift.status,
                },
                result=AuditLog.RESULT_ACCEPTED,
                details=f'{volunteer.username} registered for shift "{shift.title}".',
            )
            return True, f'Successfully registered for "{shift.title}".', signup
        except _SignupValidationError as exc:
            log_audit(
                actor=volunteer,
                action_type='SIGNUP_REJECTED',
                target_model='Shift',
                target_id=shift_id,
                old_state='',
                new_state={'reason': exc.reason_code, 'shift_id': shift_id},
                result=AuditLog.RESULT_REJECTED,
                details=exc.message,
            )
            return False, exc.message, None
        except OperationalError as exc:
            last_error = exc
            if 'locked' in str(exc).lower() and attempt < 9:
                time.sleep(0.03 * (attempt + 1) + random.uniform(0.01, 0.05))
                continue
            break
        except IntegrityError:
            msg = 'Duplicate or conflicting shift registration was blocked.'
            log_audit(
                actor=volunteer,
                action_type='SIGNUP_REJECTED',
                target_model='Shift',
                target_id=shift_id,
                old_state='',
                new_state={'reason': 'INTEGRITY_ERROR', 'shift_id': shift_id},
                result=AuditLog.RESULT_REJECTED,
                details=msg,
            )
            return False, msg, None

    msg = f'Unable to complete registration right now: {last_error}'
    log_audit(
        actor=volunteer,
        action_type='SIGNUP_REJECTED',
        target_model='Shift',
        target_id=shift_id,
        old_state='',
        new_state={'reason': 'DATABASE_CONTENTION'},
        result=AuditLog.RESULT_REJECTED,
        details=msg,
    )
    return False, 'The system is busy processing another request. Please try again.', None


def cancel_volunteer_signup(actor, signup_id):
    """
    Cancel a confirmed shift signup and free its capacity slot atomically.

    Returns (success: bool, message: str).
    """
    try:
        with transaction.atomic():
            signup = Signup.objects.select_for_update().select_related('shift', 'volunteer').get(pk=signup_id)
            if signup.volunteer_id != actor.id and not actor.is_admin_role:
                raise _SignupValidationError('You are not authorized to cancel this registration.', 'UNAUTHORIZED')

            if signup.status != Signup.STATUS_CONFIRMED:
                raise _SignupValidationError('This registration has already been cancelled.', 'ALREADY_CANCELLED')

            Shift.objects.filter(pk=signup.shift_id).update(version=F('version') + 1)
            shift = Shift.objects.select_for_update().get(pk=signup.shift_id)

            if shift.status == Shift.STATUS_COMPLETED:
                raise _SignupValidationError('Cannot cancel registration for a completed shift.', 'SHIFT_COMPLETED')

            old_shift_status = shift.status
            signup.status = Signup.STATUS_CANCELLED
            signup.cancelled_at = timezone.now()
            signup.save(update_fields=['status', 'cancelled_at', 'updated_at'])

            # Remove pending attendance so roster reflects active signups only.
            Attendance.objects.filter(signup=signup, status=Attendance.STATUS_PENDING).delete()
            shift.sync_status(save=True)
    except Signup.DoesNotExist:
        msg = 'Registration record not found.'
        log_audit(
            actor=actor,
            action_type='SIGNUP_CANCEL_REJECTED',
            target_model='Signup',
            target_id=signup_id,
            old_state='',
            new_state={'reason': 'NOT_FOUND'},
            result=AuditLog.RESULT_REJECTED,
            details=msg,
        )
        return False, msg
    except _SignupValidationError as exc:
        log_audit(
            actor=actor,
            action_type='SIGNUP_CANCEL_REJECTED',
            target_model='Signup',
            target_id=signup_id,
            old_state='',
            new_state={'reason': exc.reason_code},
            result=AuditLog.RESULT_REJECTED,
            details=exc.message,
        )
        return False, exc.message

    log_audit(
        actor=actor,
        action_type='SIGNUP_CANCELLED',
        target_model='Signup',
        target_id=signup.id,
        old_state={'status': Signup.STATUS_CONFIRMED, 'shift_status': old_shift_status},
        new_state={'status': Signup.STATUS_CANCELLED, 'shift_status': shift.status},
        result=AuditLog.RESULT_ACCEPTED,
        details=f'Cancelled registration for {signup.volunteer.username} on shift "{shift.title}".',
    )
    return True, f'Registration for "{shift.title}" has been cancelled.'
