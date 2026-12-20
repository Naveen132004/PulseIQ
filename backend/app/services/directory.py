"""What any logged-in user can see: approved hospitals, verified doctors and free slots."""

import uuid
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta, timezone

from sqlalchemy import Select, or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Appointment, AvailabilityRule, Department, DoctorProfile, Hospital, User
from app.schemas.care import DoctorPublic

# India has one time zone and no daylight saving, so a fixed offset is exact.
IST = timezone(timedelta(hours=5, minutes=30))
SLOT = timedelta(minutes=30)
BOOKING_DAYS = 60
LIVE = ("requested", "accepted")
NO_DOCTOR = AppError(404, "not_found", "This doctor isn't available on PulseIQ.")


def _listed() -> Select[DoctorProfile, Hospital | None, Department | None]:
    """Doctors that patients may see: verified, active, and not under an unapproved hospital."""
    return (
        select(DoctorProfile, Hospital, Department)
        .join(User, User.id == DoctorProfile.user_id)
        .outerjoin(Hospital, Hospital.id == DoctorProfile.hospital_id)
        .outerjoin(Department, Department.id == DoctorProfile.department_id)
        .where(
            DoctorProfile.verification_status == "verified",
            DoctorProfile.is_active,
            User.is_active,
            or_(DoctorProfile.hospital_id.is_(None), Hospital.status == "approved"),
        )
    )


def _public(
    doctor: DoctorProfile, hospital: Hospital | None, department: Department | None
) -> DoctorPublic:
    return DoctorPublic(
        id=doctor.id,
        full_name=doctor.full_name,
        specialization=doctor.specialization,
        qualifications=doctor.qualifications,
        years_experience=doctor.years_experience,
        bio=doctor.bio,
        hospital_name=hospital.name if hospital else None,
        department_name=department.name if department else None,
        city=hospital.city if hospital else None,
    )


def search_doctors(
    db: Session, text: str | None, specialization: str | None, hospital_id: uuid.UUID | None
) -> list[DoctorPublic]:
    query = _listed()
    if text:
        query = query.where(
            or_(
                DoctorProfile.full_name.icontains(text, autoescape=True),
                Hospital.name.icontains(text, autoescape=True),
                Hospital.city.icontains(text, autoescape=True),
            )
        )
    if specialization:
        query = query.where(DoctorProfile.specialization == specialization)
    if hospital_id:
        query = query.where(DoctorProfile.hospital_id == hospital_id)
    rows = db.execute(query.order_by(DoctorProfile.full_name, DoctorProfile.id).limit(50))
    return [_public(*row) for row in rows]


def get_doctor(db: Session, doctor_id: uuid.UUID) -> DoctorPublic:
    row = db.execute(_listed().where(DoctorProfile.id == doctor_id)).first()
    if row is None:
        raise NO_DOCTOR
    return _public(*row)


def hospitals(db: Session) -> Sequence[Hospital]:
    return db.scalars(
        select(Hospital).where(Hospital.status == "approved").order_by(Hospital.name)
    ).all()


def free_slots(db: Session, doctor_id: uuid.UUID, day: date) -> list[datetime]:
    """Half-hour slots on one Indian calendar day that are in the future and not taken."""
    get_doctor(db, doctor_id)
    now = datetime.now(UTC)
    today = now.astimezone(IST).date()
    if not today <= day <= today + timedelta(days=BOOKING_DAYS):
        return []
    rules = db.scalars(
        select(AvailabilityRule).where(
            AvailabilityRule.doctor_id == doctor_id, AvailabilityRule.weekday == day.weekday()
        )
    ).all()
    start_of_day = datetime.combine(day, datetime.min.time(), IST)
    taken = set(
        db.scalars(
            select(Appointment.starts_at).where(
                Appointment.doctor_id == doctor_id,
                Appointment.status.in_(LIVE),
                Appointment.starts_at >= start_of_day,
                Appointment.starts_at < start_of_day + timedelta(days=1),
            )
        )
    )
    slots = set()
    for rule in rules:
        slot = datetime.combine(day, rule.start_time, IST)
        end = datetime.combine(day, rule.end_time, IST)
        while slot + SLOT <= end:
            if slot > now and slot not in taken:
                slots.add(slot)
            slot += SLOT
    return sorted(slots)
