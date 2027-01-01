"""Consent records: what each patient has allowed each doctor to read, and who read what."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import ColumnElement, func, select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import (
    AccessLog,
    Appointment,
    Consent,
    ConsentReport,
    ConsentRequest,
    DoctorProfile,
    MedicalReport,
    PatientProfile,
)
from app.schemas.care import (
    AccessLogOut,
    ConsentIn,
    ConsentOut,
    ConsentRequestIn,
    ConsentRequestOut,
    PatientAccess,
    Scope,
)
from app.services import audit, directory, notices

NOT_SHARED = AppError(403, "not_shared", "The patient has not shared this with you.")


def _is_active() -> ColumnElement[bool]:
    return Consent.revoked_at.is_(None) & (Consent.expires_at > datetime.now(UTC))


def active_consent(
    db: Session, doctor_id: uuid.UUID, patient_id: uuid.UUID, scope: Scope | None = None
) -> Consent | None:
    """The one live consent between this pair, if it covers the scope."""
    query = select(Consent).where(
        Consent.doctor_id == doctor_id, Consent.patient_id == patient_id, _is_active()
    )
    if scope:
        query = query.where(Consent.scopes.contains([scope.value]))
    return db.scalar(query)


def report_ids(db: Session, consent_id: uuid.UUID) -> list[uuid.UUID]:
    query = select(ConsentReport.report_id).where(ConsentReport.consent_id == consent_id)
    return list(db.scalars(query))


def _end_active(db: Session, patient_id: uuid.UUID, *where: ColumnElement[bool]) -> int:
    result = db.execute(
        update(Consent)
        .where(Consent.patient_id == patient_id, _is_active(), *where)
        .values(revoked_at=datetime.now(UTC))
    )
    return int(result.rowcount)  # type: ignore[attr-defined]


def grant(db: Session, patient: PatientProfile, data: ConsentIn) -> uuid.UUID:
    """Replaces any earlier consent to the same doctor, so one pair has one set of rules."""
    directory.get_doctor(db, data.doctor_id)
    chosen = set(data.report_ids)
    owned = select(func.count()).where(
        MedicalReport.patient_id == patient.id, MedicalReport.id.in_(chosen)
    )
    if db.scalar(owned) != len(chosen):
        raise AppError(404, "not_found", "One of the chosen reports doesn't exist.")
    _end_active(db, patient.id, Consent.doctor_id == data.doctor_id)
    consent = Consent(
        id=uuid.uuid4(),
        patient_id=patient.id,
        doctor_id=data.doctor_id,
        scopes=sorted({scope.value for scope in data.scopes}),
        purpose=data.purpose,
        expires_at=datetime.now(UTC) + timedelta(days=data.days),
    )
    db.add(consent)
    db.flush()
    db.add_all(ConsentReport(consent_id=consent.id, report_id=report) for report in chosen)
    db.execute(
        update(ConsentRequest)
        .where(
            ConsentRequest.patient_id == patient.id,
            ConsentRequest.doctor_id == data.doctor_id,
            ConsentRequest.status == "pending",
        )
        .values(status="answered")
    )
    audit.record(db, "consent.granted", patient.user_id, consent.id)
    message = "A patient shared part of their record with you."
    notices.tell_doctor(db, data.doctor_id, "sharing", message)
    db.commit()
    return consent.id


def revoke(db: Session, patient: PatientProfile, consent_id: uuid.UUID) -> None:
    """Takes effect on the doctor's very next request, so the doctor is not told separately."""
    if not _end_active(db, patient.id, Consent.id == consent_id):
        raise AppError(404, "not_found", "This sharing has already ended.")
    audit.record(db, "consent.revoked", patient.user_id, consent_id)
    db.commit()


def for_patient(db: Session, patient_id: uuid.UUID) -> list[ConsentOut]:
    rows = db.execute(
        select(Consent, DoctorProfile.full_name, DoctorProfile.specialization)
        .join(DoctorProfile, DoctorProfile.id == Consent.doctor_id)
        .where(Consent.patient_id == patient_id)
        .order_by(Consent.created_at.desc())
        .limit(100)
    )
    now = datetime.now(UTC)
    return [
        ConsentOut(
            id=c.id,
            doctor_id=c.doctor_id,
            doctor_name=name,
            specialization=specialization,
            scopes=[Scope(scope) for scope in c.scopes],
            report_ids=report_ids(db, c.id),
            purpose=c.purpose,
            created_at=c.created_at,
            expires_at=c.expires_at,
            revoked_at=c.revoked_at,
            active=c.revoked_at is None and c.expires_at > now,
        )
        for c, name, specialization in rows
    ]


def _has_appointment(db: Session, doctor_id: uuid.UUID, patient_id: uuid.UUID) -> bool:
    query = select(Appointment.id).where(
        Appointment.doctor_id == doctor_id,
        Appointment.patient_id == patient_id,
        Appointment.status.in_(("requested", "accepted", "completed")),
    )
    return db.scalar(query.limit(1)) is not None


def _pending(doctor_id: uuid.UUID, patient_id: uuid.UUID) -> ColumnElement[bool]:
    return (
        (ConsentRequest.doctor_id == doctor_id)
        & (ConsentRequest.patient_id == patient_id)
        & (ConsentRequest.status == "pending")
    )


def access(db: Session, doctor_id: uuid.UUID, patient_id: uuid.UUID) -> PatientAccess:
    """What this doctor may see. Unknown patients and strangers get the same answer."""
    consent = active_consent(db, doctor_id, patient_id)
    patient = db.get(PatientProfile, patient_id)
    if patient is None or not (consent or _has_appointment(db, doctor_id, patient_id)):
        raise NOT_SHARED
    pending = select(ConsentRequest.id).where(_pending(doctor_id, patient_id))
    return PatientAccess(
        patient_id=patient_id,
        full_name=patient.full_name,
        scopes=[Scope(scope) for scope in consent.scopes] if consent else [],
        expires_at=consent.expires_at if consent else None,
        pending_request=db.scalar(pending.limit(1)) is not None,
    )


def shared_patients(db: Session, doctor_id: uuid.UUID) -> list[PatientAccess]:
    query = select(Consent.patient_id).where(Consent.doctor_id == doctor_id, _is_active())
    return [access(db, doctor_id, patient_id) for patient_id in db.scalars(query.limit(200))]


def request_access(
    db: Session, doctor_id: uuid.UUID, patient_id: uuid.UUID, data: ConsentRequestIn
) -> None:
    """Only a doctor the patient has booked can ask, and only one request waits at a time."""
    if not _has_appointment(db, doctor_id, patient_id):
        raise NOT_SHARED
    db.execute(
        update(ConsentRequest).where(_pending(doctor_id, patient_id)).values(status="replaced")
    )
    db.add(
        ConsentRequest(
            doctor_id=doctor_id,
            patient_id=patient_id,
            scopes=sorted({scope.value for scope in data.scopes}),
            message=data.message,
        )
    )
    doctor = db.get_one(DoctorProfile, doctor_id).full_name
    message = f"{doctor} asks to see part of your record. You decide under Privacy and Sharing."
    notices.tell_patient(db, patient_id, "sharing", message)
    db.commit()


def pending_requests(db: Session, patient_id: uuid.UUID) -> list[ConsentRequestOut]:
    rows = db.execute(
        select(ConsentRequest, DoctorProfile.full_name, DoctorProfile.specialization)
        .join(DoctorProfile, DoctorProfile.id == ConsentRequest.doctor_id)
        .where(ConsentRequest.patient_id == patient_id, ConsentRequest.status == "pending")
        .order_by(ConsentRequest.created_at.desc())
    )
    return [
        ConsentRequestOut(
            id=r.id,
            doctor_id=r.doctor_id,
            doctor_name=name,
            specialization=specialization,
            scopes=[Scope(scope) for scope in r.scopes],
            message=r.message,
            created_at=r.created_at,
        )
        for r, name, specialization in rows
    ]


def decline(db: Session, patient_id: uuid.UUID, request_id: uuid.UUID) -> None:
    result = db.execute(
        update(ConsentRequest)
        .where(
            ConsentRequest.id == request_id,
            ConsentRequest.patient_id == patient_id,
            ConsentRequest.status == "pending",
        )
        .values(status="declined")
    )
    if not result.rowcount:  # type: ignore[attr-defined]
        raise AppError(404, "not_found", "This request doesn't exist.")
    db.commit()


def log_access(db: Session, consent: Consent, scope: Scope) -> None:
    db.add(
        AccessLog(
            doctor_id=consent.doctor_id,
            patient_id=consent.patient_id,
            consent_id=consent.id,
            data_category=scope.value,
        )
    )
    db.commit()


def access_history(db: Session, patient_id: uuid.UUID) -> list[AccessLogOut]:
    rows = db.execute(
        select(AccessLog.data_category, AccessLog.at, DoctorProfile.full_name)
        .outerjoin(DoctorProfile, DoctorProfile.id == AccessLog.doctor_id)
        .where(AccessLog.patient_id == patient_id)
        .order_by(AccessLog.at.desc())
        .limit(200)
    )
    return [
        AccessLogOut(data_category=category, at=at, doctor_name=name or "Deleted account")
        for category, at, name in rows
    ]
