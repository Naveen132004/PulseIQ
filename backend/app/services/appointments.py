"""Booking and the appointment life cycle. Booking never grants access to health data."""

import uuid
from datetime import UTC, datetime
from typing import Literal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Appointment, Consultation, DoctorProfile, Hospital, PatientProfile
from app.schemas.care import (
    AppointmentIn,
    ConsultationIn,
    DoctorAppointment,
    PatientAppointment,
)
from app.services import directory, notices

NOT_FOUND = AppError(404, "not_found", "This appointment doesn't exist.")
SLOT_TAKEN = AppError(409, "slot_unavailable", "This time is no longer free. Choose another.")
SAME_TIME = AppError(
    409, "overlapping", "You already have an appointment at this time. Choose another time."
)
MAX_LIVE = 10

Action = Literal["accept", "reject", "cancel", "complete"]
# (who, action) -> (statuses it applies to, new status)
TRANSITIONS: dict[tuple[str, str], tuple[tuple[str, ...], str]] = {
    ("patient", "cancel"): (("requested", "accepted"), "cancelled"),
    ("doctor", "accept"): (("requested",), "accepted"),
    ("doctor", "reject"): (("requested",), "rejected"),
    ("doctor", "cancel"): (("accepted",), "cancelled"),
    ("doctor", "complete"): (("accepted",), "completed"),
}

TOLD = {
    "accept": "accepted",
    "reject": "can't take",
    "cancel": "cancelled",
    "complete": "completed",
}


def book(db: Session, patient: PatientProfile, data: AppointmentIn) -> Appointment:
    day = data.starts_at.astimezone(directory.IST).date()
    if data.starts_at not in directory.free_slots(db, data.doctor_id, day):
        raise SLOT_TAKEN
    live = select(Appointment.id).where(
        Appointment.patient_id == patient.id, Appointment.status.in_(directory.LIVE)
    )
    if len(db.scalars(live).all()) >= MAX_LIVE:
        raise AppError(409, "limit_reached", "You have too many open appointments.")
    _keep_apart(db, patient.id, data.starts_at)
    appointment = Appointment(
        patient_id=patient.id,
        doctor_id=data.doctor_id,
        starts_at=data.starts_at,
        status="requested",
        reason=data.reason,
    )
    db.add(appointment)
    message = f"A patient asked for an appointment on {notices.when(data.starts_at)}."
    try:
        notices.tell_doctor(db, data.doctor_id, "appointment", message)
        db.commit()
    except IntegrityError as exc:  # booked a moment ago, by someone else or in another tab
        db.rollback()
        raise _conflict(exc) from exc
    return appointment


def _keep_apart(
    db: Session, patient_id: uuid.UUID, starts_at: datetime, moving: uuid.UUID | None = None
) -> None:
    """A patient can't be with two doctors at once."""
    query = select(Appointment.id).where(
        Appointment.patient_id == patient_id,
        Appointment.status.in_(directory.LIVE),
        Appointment.starts_at == starts_at,
    )
    if any(found != moving for found in db.scalars(query)):
        raise SAME_TIME


def _conflict(exc: IntegrityError) -> AppError:
    return SAME_TIME if "uq_appointments_patient_time" in str(exc.orig) else SLOT_TAKEN


def for_patient(db: Session, patient_id: uuid.UUID) -> list[PatientAppointment]:
    rows = db.execute(
        select(Appointment, DoctorProfile, Hospital.name, Consultation.id)
        .join(DoctorProfile, DoctorProfile.id == Appointment.doctor_id)
        .outerjoin(Hospital, Hospital.id == DoctorProfile.hospital_id)
        .outerjoin(Consultation, Consultation.appointment_id == Appointment.id)
        .where(Appointment.patient_id == patient_id)
        .order_by(Appointment.starts_at.desc())
        .limit(200)
    )
    return [
        PatientAppointment(
            id=a.id,
            starts_at=a.starts_at,
            status=a.status,
            reason=a.reason,
            has_consultation=consultation is not None,
            doctor_id=doctor.id,
            doctor_name=doctor.full_name,
            specialization=doctor.specialization,
            hospital_name=hospital,
        )
        for a, doctor, hospital, consultation in rows
    ]


def for_doctor(db: Session, doctor_id: uuid.UUID) -> list[DoctorAppointment]:
    """Includes the patient's name and stated reason, which the patient gave when booking."""
    rows = db.execute(
        select(Appointment, PatientProfile.full_name, Consultation.id)
        .join(PatientProfile, PatientProfile.id == Appointment.patient_id)
        .outerjoin(Consultation, Consultation.appointment_id == Appointment.id)
        .where(Appointment.doctor_id == doctor_id)
        .order_by(Appointment.starts_at.desc())
        .limit(200)
    )
    return [
        DoctorAppointment(
            id=a.id,
            starts_at=a.starts_at,
            status=a.status,
            reason=a.reason,
            has_consultation=consultation is not None,
            patient_id=a.patient_id,
            patient_name=name,
        )
        for a, name, consultation in rows
    ]


def _own(
    db: Session,
    appointment_id: uuid.UUID,
    patient_id: uuid.UUID | None = None,
    doctor_id: uuid.UUID | None = None,
) -> Appointment:
    appointment = db.scalar(
        select(Appointment).where(Appointment.id == appointment_id).with_for_update()
    )
    # Exactly one of the two is given: the caller's own patient or doctor profile.
    owner = appointment and (appointment.patient_id if patient_id else appointment.doctor_id)
    if appointment is None or owner != (patient_id or doctor_id):
        raise NOT_FOUND
    return appointment


def transition(
    db: Session,
    appointment_id: uuid.UUID,
    action: str,
    patient_id: uuid.UUID | None = None,
    doctor_id: uuid.UUID | None = None,
) -> None:
    appointment = _own(db, appointment_id, patient_id, doctor_id)
    allowed, new_status = TRANSITIONS["patient" if patient_id else "doctor", action]
    if appointment.status not in allowed:
        raise AppError(409, "wrong_status", f"This appointment is already {appointment.status}.")
    if action == "complete" and appointment.starts_at > datetime.now(UTC):
        raise AppError(409, "too_early", "An appointment can't be completed before it starts.")
    appointment.status = new_status
    at = notices.when(appointment.starts_at)
    if patient_id:
        message = f"A patient cancelled their appointment on {at}."
        notices.tell_doctor(db, appointment.doctor_id, "appointment", message)
    else:
        doctor = db.get_one(DoctorProfile, appointment.doctor_id).full_name
        message = f"{doctor} {TOLD[action]} your appointment on {at}."
        notices.tell_patient(db, appointment.patient_id, "appointment", message)
    db.commit()


def reschedule(
    db: Session, appointment_id: uuid.UUID, patient_id: uuid.UUID, starts_at: datetime
) -> None:
    """Moves an open appointment to another free time. The doctor has to accept the new time."""
    appointment = _own(db, appointment_id, patient_id=patient_id)
    if appointment.status not in directory.LIVE:
        raise AppError(409, "wrong_status", f"This appointment is already {appointment.status}.")
    day = starts_at.astimezone(directory.IST).date()
    if starts_at not in directory.free_slots(db, appointment.doctor_id, day):
        raise SLOT_TAKEN
    _keep_apart(db, patient_id, starts_at, moving=appointment.id)
    message = (
        f"A patient asked to move their appointment on {notices.when(appointment.starts_at)} "
        f"to {notices.when(starts_at)}."
    )
    appointment.starts_at = starts_at
    appointment.status = "requested"
    try:
        notices.tell_doctor(db, appointment.doctor_id, "appointment", message)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise _conflict(exc) from exc


def consultation(
    db: Session,
    appointment_id: uuid.UUID,
    patient_id: uuid.UUID | None = None,
    doctor_id: uuid.UUID | None = None,
) -> Consultation:
    _own(db, appointment_id, patient_id, doctor_id)
    found = db.scalar(select(Consultation).where(Consultation.appointment_id == appointment_id))
    if found is None:
        raise AppError(404, "not_found", "No notes have been written for this appointment.")
    return found


def write_consultation(
    db: Session, appointment_id: uuid.UUID, doctor_id: uuid.UUID, data: ConsultationIn
) -> Consultation:
    appointment = _own(db, appointment_id, doctor_id=doctor_id)
    if appointment.status not in ("accepted", "completed"):
        raise AppError(409, "wrong_status", "Notes can be written only for accepted appointments.")
    found = db.scalar(select(Consultation).where(Consultation.appointment_id == appointment_id))
    if found is None:
        found = Consultation(appointment_id=appointment_id, notes=data.notes)
        db.add(found)
    for name, value in data.model_dump().items():
        setattr(found, name, value)
    doctor = db.get_one(DoctorProfile, doctor_id).full_name
    message = f"{doctor} wrote notes for your visit on {notices.when(appointment.starts_at)}."
    # Later corrections to the notes are not announced again.
    notices.tell_patient(
        db, appointment.patient_id, "appointment", message, f"notes:{appointment_id}"
    )
    db.commit()
    db.refresh(found)
    return found
