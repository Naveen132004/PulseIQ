"""Messages shown inside PulseIQ. Nothing here emails, calls or contacts anyone."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import (
    Appointment,
    Consultation,
    DoctorProfile,
    Notification,
    PatientProfile,
    Reminder,
)
from app.schemas.notices import Kind, NotificationOut, Notifications
from app.services.directory import IST

SHOWN = 50
KEPT = timedelta(days=90)
# If the scheduler was stopped, reminders up to this old are still shown when it returns.
CATCH_UP = timedelta(hours=1)
VISIT_NOTICE = timedelta(hours=24)


def when(moment: datetime) -> str:
    """For example "5 Jan 2027, 9:30 am"."""
    local = moment.astimezone(IST)
    hour = local.hour % 12 or 12
    return f"{local.day} {local:%b %Y}, {hour}:{local:%M} {'am' if local.hour < 12 else 'pm'}"


def tell(db: Session, user_id: uuid.UUID, kind: Kind, message: str, key: str | None = None) -> None:
    """Adds a message to the caller's transaction. One with a key is only ever added once.

    Never pass a health value, or a patient's name in a message to someone else.
    """
    db.execute(
        insert(Notification)
        .values(user_id=user_id, kind=kind, text=message, key=key)
        .on_conflict_do_nothing(index_elements=["user_id", "key"])
    )


def tell_patient(
    db: Session, patient_id: uuid.UUID, kind: Kind, message: str, key: str | None = None
) -> None:
    query = select(PatientProfile.user_id).where(PatientProfile.id == patient_id)
    tell(db, db.scalars(query).one(), kind, message, key)


def tell_doctor(db: Session, doctor_id: uuid.UUID, kind: Kind, message: str) -> None:
    query = select(DoctorProfile.user_id).where(DoctorProfile.id == doctor_id)
    tell(db, db.scalars(query).one(), kind, message)


def for_user(db: Session, user_id: uuid.UUID) -> Notifications:
    mine = Notification.user_id == user_id
    newest = select(Notification).where(mine).order_by(Notification.created_at.desc()).limit(SHOWN)
    unread = select(func.count()).select_from(Notification)
    return Notifications(
        unread=db.scalar(unread.where(mine, Notification.read_at.is_(None))) or 0,
        items=[NotificationOut.model_validate(row) for row in db.scalars(newest)],
    )


def mark_read(db: Session, user_id: uuid.UUID, notification_id: uuid.UUID | None = None) -> None:
    """One message, or all of them when no ID is given."""
    query = update(Notification).where(
        Notification.user_id == user_id, Notification.read_at.is_(None)
    )
    if notification_id:
        query = query.where(Notification.id == notification_id)
    db.execute(query.values(read_at=datetime.now(UTC)))
    db.commit()


def send_due(db: Session, now: datetime) -> None:
    """Run every minute by the scheduler. Running it twice adds nothing."""
    _reminders(db, now)
    _visits(db, now)
    _follow_ups(db, now)
    db.execute(delete(Notification).where(Notification.created_at < now - KEPT))
    db.commit()


def _reminders(db: Session, now: datetime) -> None:
    # Reads every active reminder each minute, which is fine for thousands of them. With many
    # more, store each one's next due time and index it.
    rows = db.execute(
        select(Reminder, PatientProfile.user_id)
        .join(PatientProfile, PatientProfile.id == Reminder.patient_id)
        .where(Reminder.active)
    )
    today = now.astimezone(IST).date()
    for reminder, user_id in rows:
        for day in (today, today - timedelta(days=1)):  # yesterday matters just after midnight
            due = datetime.combine(day, reminder.at_time, IST)
            # A reminder set at 9:30 for 9:00 starts the next time, not at once.
            if day.weekday() in reminder.days and reminder.updated_at < due <= now < due + CATCH_UP:
                tell(db, user_id, "reminder", reminder.label, f"reminder:{reminder.id}:{day}")


def _visits(db: Session, now: datetime) -> None:
    rows = db.execute(
        select(Appointment, DoctorProfile.full_name)
        .join(DoctorProfile, DoctorProfile.id == Appointment.doctor_id)
        .where(
            Appointment.status == "accepted",
            Appointment.starts_at > now,
            Appointment.starts_at <= now + VISIT_NOTICE,
        )
    )
    for visit, doctor in rows:
        message = f"Coming up: your appointment with {doctor} on {when(visit.starts_at)}."
        key = f"visit:{visit.id}:{int(visit.starts_at.timestamp())}"
        tell_patient(db, visit.patient_id, "appointment", message, key)


def _follow_ups(db: Session, now: datetime) -> None:
    today = now.astimezone(IST).date()
    rows = db.execute(
        select(Consultation.id, Appointment.patient_id, DoctorProfile.full_name)
        .join(Appointment, Appointment.id == Consultation.appointment_id)
        .join(DoctorProfile, DoctorProfile.id == Appointment.doctor_id)
        .where(Consultation.follow_up_on == today)
    )
    for consultation_id, patient_id, doctor in rows:
        message = (
            f"{doctor} suggested a follow-up visit today. You can book one under Find Doctors."
        )
        tell_patient(db, patient_id, "appointment", message, f"followup:{consultation_id}:{today}")
