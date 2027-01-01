"""A doctor's own profile and hours, and review of doctors."""

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import AvailabilityRule, DoctorProfile, Hospital, User
from app.schemas.care import AvailabilityIn, DoctorProfileIn, PendingDoctorOut
from app.services import audit, notices

# Changing any of these means the earlier review no longer applies.
REVIEWED_FIELDS = ("full_name", "registration_no", "council", "hospital_id")


def update_profile(db: Session, doctor: DoctorProfile, data: DoctorProfileIn) -> DoctorProfile:
    if data.hospital_id and data.hospital_id != doctor.hospital_id:
        hospital = db.get(Hospital, data.hospital_id)
        if hospital is None or hospital.status != "approved":
            raise AppError(404, "not_found", "This hospital isn't available on PulseIQ.")
    if any(getattr(doctor, name) != getattr(data, name) for name in REVIEWED_FIELDS):
        doctor.verification_status = "pending"
    if data.hospital_id != doctor.hospital_id:
        doctor.department_id = None
    for name, value in data.model_dump().items():
        setattr(doctor, name, value)
    db.commit()
    db.refresh(doctor)
    return doctor


def availability(db: Session, doctor_id: uuid.UUID) -> Sequence[AvailabilityRule]:
    query = select(AvailabilityRule).where(AvailabilityRule.doctor_id == doctor_id)
    return db.scalars(query.order_by(AvailabilityRule.weekday, AvailabilityRule.start_time)).all()


def set_availability(
    db: Session, doctor_id: uuid.UUID, data: AvailabilityIn
) -> Sequence[AvailabilityRule]:
    """Replaces the weekly hours. Appointments already booked are not affected."""
    for rule in availability(db, doctor_id):
        db.delete(rule)
    db.add_all(AvailabilityRule(doctor_id=doctor_id, **rule.model_dump()) for rule in data.rules)
    db.commit()
    return availability(db, doctor_id)


def decide(db: Session, doctor: DoctorProfile, approve: bool, reviewer: uuid.UUID) -> DoctorProfile:
    doctor.verification_status = "verified" if approve else "rejected"
    audit.record(db, f"doctor.{doctor.verification_status}", reviewer, doctor.id)
    message = (
        "Your registration was approved. Patients can find you once you set your hours."
        if approve
        else "Your registration was not approved. Check the details in your profile."
    )
    notices.tell(db, doctor.user_id, "account", message)
    db.commit()
    db.refresh(doctor)
    return doctor


def get(db: Session, doctor_id: uuid.UUID, hospital_id: uuid.UUID | None = None) -> DoctorProfile:
    """Any doctor, or only one that belongs to the given hospital."""
    doctor = db.get(DoctorProfile, doctor_id)
    if doctor is None or (hospital_id and doctor.hospital_id != hospital_id):
        raise AppError(404, "not_found", "This doctor doesn't exist.")
    return doctor


def awaiting_review(db: Session) -> list[PendingDoctorOut]:
    rows = db.execute(
        select(DoctorProfile, Hospital.name)
        .outerjoin(Hospital, Hospital.id == DoctorProfile.hospital_id)
        .join(User, User.id == DoctorProfile.user_id)
        .where(DoctorProfile.verification_status == "pending", ~User.signup_pending)
        .order_by(DoctorProfile.created_at)
        .limit(200)
    )
    return [
        PendingDoctorOut.model_validate(doctor).model_copy(update={"hospital_name": name})
        for doctor, name in rows
    ]
