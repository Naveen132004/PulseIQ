"""Deleting an account at its owner's request."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import ColumnElement, delete, or_, select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import verify_password
from app.models import (
    Appointment,
    AvailabilityRule,
    Consent,
    ConsentRequest,
    DoctorProfile,
    MedicalReport,
    PatientProfile,
    RoleCode,
    SosEvent,
    User,
    UserSession,
)
from app.services import audit, directory, notices, records


def delete_account(db: Session, user: User, password: str) -> None:
    """Deletes the account and what it owns. The audit trail keeps only its random ID.

    A doctor who has seen patients is closed instead: their name stays on those patients'
    appointments and notes, which belong to the patients, and everything else about them goes.
    """
    if not verify_password(password, user.password_hash):
        raise AppError(403, "wrong_password", "The password is incorrect.")
    if user.role == RoleCode.PLATFORM_ADMIN:
        raise AppError(409, "administrator", "An administrator account can't be deleted here.")
    user_id = user.id
    if user.role == RoleCode.PATIENT:
        _remove_files(db, user_id)
    if user.role != RoleCode.DOCTOR or not _close_doctor(db, user):
        db.execute(delete(User).where(User.id == user_id))
    audit.record(db, "account.deleted", user_id)
    db.commit()


def _remove_files(db: Session, user_id: uuid.UUID) -> None:
    """Files go first. If storage fails, nothing else is deleted and the person can try again."""
    # The lock stops an upload in another tab from adding a file while this runs.
    patient = db.scalars(
        select(PatientProfile).where(PatientProfile.user_id == user_id).with_for_update()
    ).one()
    active_sos = select(SosEvent.id).where(
        SosEvent.patient_id == patient.id, SosEvent.status == "active"
    )
    if db.scalar(active_sos):
        raise AppError(409, "sos_active", "End your SOS before deleting your account.")
    keys = select(MedicalReport.storage_key).where(MedicalReport.patient_id == patient.id)
    records.delete_files(list(db.scalars(keys)))
    for visit in _open_visits(db, Appointment.patient_id == patient.id):
        message = f"A patient cancelled their appointment on {notices.when(visit.starts_at)}."
        notices.tell_doctor(db, visit.doctor_id, "appointment", message)


def _open_visits(db: Session, whose: ColumnElement[bool]) -> list[Appointment]:
    query = select(Appointment).where(
        whose,
        Appointment.status.in_(directory.LIVE),
        Appointment.starts_at > datetime.now(UTC),
    )
    return list(db.scalars(query))


def _close_doctor(db: Session, user: User) -> bool:
    """Returns False if no patient has anything from this doctor, so nothing has to be kept."""
    doctor = db.scalars(
        select(DoctorProfile).where(DoctorProfile.user_id == user.id).with_for_update()
    ).one()
    involved = select(DoctorProfile.id).where(
        DoctorProfile.id == doctor.id,
        or_(
            select(Appointment.id).where(Appointment.doctor_id == doctor.id).exists(),
            select(Consent.id).where(Consent.doctor_id == doctor.id).exists(),
        ),
    )
    if db.scalar(involved) is None:
        return False
    for visit in _open_visits(db, Appointment.doctor_id == doctor.id):
        message = (
            f"{doctor.full_name} left PulseIQ, so your appointment on "
            f"{notices.when(visit.starts_at)} was cancelled."
        )
        notices.tell_patient(db, visit.patient_id, "appointment", message)
    db.execute(
        update(Appointment)
        .where(Appointment.doctor_id == doctor.id, Appointment.status.in_(directory.LIVE))
        .values(status="cancelled")
    )
    db.execute(
        update(Consent)
        .where(Consent.doctor_id == doctor.id, Consent.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    for owned in (ConsentRequest, AvailabilityRule):
        db.execute(delete(owned).where(owned.doctor_id == doctor.id))
    db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    doctor.is_active = False
    doctor.verification_status = "rejected"
    doctor.registration_no = doctor.council = "Deleted"
    doctor.qualifications = doctor.years_experience = doctor.bio = None
    doctor.consultation_fee = doctor.city = None
    doctor.hospital_id = doctor.department_id = None
    user.email = f"{user.id}@deleted.invalid"
    user.password_hash = "deleted"  # noqa: S105 - not a hash, so no password can match it
    user.is_active = False
    return True
