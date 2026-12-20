"""A patient's appointments, and their control over who sees their data."""

import uuid

from fastapi import APIRouter

from app.core.rate_limit import limit
from app.policy.access import CurrentPatient, Db
from app.schemas import care
from app.services import appointments, consents

router = APIRouter(prefix="/patient", tags=["patient care and sharing"])


@router.get("/appointments")
def list_appointments(patient: CurrentPatient, db: Db) -> list[care.PatientAppointment]:
    return appointments.for_patient(db, patient.id)


@router.post("/appointments", status_code=204)
def book_appointment(data: care.AppointmentIn, patient: CurrentPatient, db: Db) -> None:
    """Booking shares nothing. Sharing is a separate choice under consents."""
    limit("book", str(patient.id), 20)
    appointments.book(db, patient, data)


@router.post("/appointments/{appointment_id}/cancel", status_code=204)
def cancel_appointment(appointment_id: uuid.UUID, patient: CurrentPatient, db: Db) -> None:
    appointments.transition(db, appointment_id, "cancel", patient_id=patient.id)


@router.post("/appointments/{appointment_id}/reschedule", status_code=204)
def reschedule_appointment(
    appointment_id: uuid.UUID, data: care.RescheduleIn, patient: CurrentPatient, db: Db
) -> None:
    """The doctor is asked to accept the new time."""
    limit("book", str(patient.id), 20)
    appointments.reschedule(db, appointment_id, patient.id, data.starts_at)


@router.get("/appointments/{appointment_id}/consultation")
def read_consultation(
    appointment_id: uuid.UUID, patient: CurrentPatient, db: Db
) -> care.ConsultationOut:
    found = appointments.consultation(db, appointment_id, patient_id=patient.id)
    return care.ConsultationOut.model_validate(found)


@router.get("/consents")
def list_consents(patient: CurrentPatient, db: Db) -> list[care.ConsentOut]:
    return consents.for_patient(db, patient.id)


@router.post("/consents", status_code=204)
def grant_consent(data: care.ConsentIn, patient: CurrentPatient, db: Db) -> None:
    """Replaces any earlier sharing with the same doctor."""
    consents.grant(db, patient, data)


@router.delete("/consents/{consent_id}", status_code=204)
def revoke_consent(consent_id: uuid.UUID, patient: CurrentPatient, db: Db) -> None:
    consents.revoke(db, patient, consent_id)


@router.get("/consent-requests")
def list_requests(patient: CurrentPatient, db: Db) -> list[care.ConsentRequestOut]:
    return consents.pending_requests(db, patient.id)


@router.post("/consent-requests/{request_id}/decline", status_code=204)
def decline_request(request_id: uuid.UUID, patient: CurrentPatient, db: Db) -> None:
    consents.decline(db, patient.id, request_id)


@router.get("/access-history")
def access_history(patient: CurrentPatient, db: Db) -> list[care.AccessLogOut]:
    """Every time a doctor opened part of your record."""
    return consents.access_history(db, patient.id)
