import uuid
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, Response

from app import models
from app.core.errors import AppError
from app.core.rate_limit import limit
from app.policy.access import AnyCaller, CurrentDoctor, Db, VerifiedDoctor
from app.policy.consent import authorize
from app.schemas import care, health, patient
from app.services import appointments, claims, consents, doctors, measurements, patients, records

router = APIRouter(prefix="/doctor", tags=["doctor"])


@router.get("/profile")
def read_profile(doctor: CurrentDoctor) -> care.DoctorProfileOut:
    return care.DoctorProfileOut.model_validate(doctor)


@router.put("/profile")
def update_profile(
    data: care.DoctorProfileIn, doctor: CurrentDoctor, db: Db
) -> care.DoctorProfileOut:
    """Changing your name, registration or hospital sends the profile back for review."""
    return care.DoctorProfileOut.model_validate(doctors.update_profile(db, doctor, data))


@router.get("/availability")
def read_availability(doctor: VerifiedDoctor, db: Db) -> list[care.AvailabilityRuleIO]:
    rules = doctors.availability(db, doctor.id)
    return [care.AvailabilityRuleIO.model_validate(rule) for rule in rules]


@router.put("/availability")
def set_availability(
    data: care.AvailabilityIn, doctor: VerifiedDoctor, db: Db
) -> list[care.AvailabilityRuleIO]:
    rules = doctors.set_availability(db, doctor.id, data)
    return [care.AvailabilityRuleIO.model_validate(rule) for rule in rules]


@router.get("/appointments")
def list_appointments(doctor: VerifiedDoctor, db: Db) -> list[care.DoctorAppointment]:
    return appointments.for_doctor(db, doctor.id)


@router.post("/appointments/{appointment_id}/{action}", status_code=204)
def change_appointment(
    appointment_id: uuid.UUID,
    action: Literal["accept", "reject", "cancel", "complete"],
    doctor: VerifiedDoctor,
    db: Db,
) -> None:
    appointments.transition(db, appointment_id, action, doctor_id=doctor.id)


@router.get("/appointments/{appointment_id}/consultation")
def read_consultation(
    appointment_id: uuid.UUID, doctor: VerifiedDoctor, db: Db
) -> care.ConsultationOut:
    found = appointments.consultation(db, appointment_id, doctor_id=doctor.id)
    return care.ConsultationOut.model_validate(found)


@router.put("/appointments/{appointment_id}/consultation")
def write_consultation(
    appointment_id: uuid.UUID, data: care.ConsultationIn, doctor: VerifiedDoctor, db: Db
) -> care.ConsultationOut:
    saved = appointments.write_consultation(db, appointment_id, doctor.id, data)
    return care.ConsultationOut.model_validate(saved)


# A patient's data. Every endpoint below names the one category it needs.


@router.get("/patients")
def shared_patients(doctor: VerifiedDoctor, db: Db) -> list[care.PatientAccess]:
    """Patients who are sharing something with you now."""
    return consents.shared_patients(db, doctor.id)


@router.get("/patients/{patient_id}")
def patient_access(patient_id: uuid.UUID, doctor: VerifiedDoctor, db: Db) -> care.PatientAccess:
    return consents.access(db, doctor.id, patient_id)


@router.post("/patients/{patient_id}/consent-requests", status_code=204)
def request_access(
    patient_id: uuid.UUID, data: care.ConsentRequestIn, doctor: VerifiedDoctor, db: Db
) -> None:
    consents.request_access(db, doctor.id, patient_id, data)


@router.get("/patients/{patient_id}/summary")
def summary(patient_id: uuid.UUID, doctor: VerifiedDoctor, db: Db) -> patient.ProfileOut:
    authorize(db, doctor, patient_id, care.Scope.PROFILE)
    return patients.profile_out(db.get_one(models.PatientProfile, patient_id))


@router.get("/patients/{patient_id}/history")
def history(patient_id: uuid.UUID, doctor: VerifiedDoctor, db: Db) -> care.HistoryOut:
    authorize(db, doctor, patient_id, care.Scope.HISTORY)
    return care.HistoryOut.model_validate(
        {
            "conditions": patients.list_items(db, models.MedicalCondition, patient_id),
            "surgeries": patients.list_items(db, models.Surgery, patient_id),
        },
        from_attributes=True,
    )


@router.get("/patients/{patient_id}/medications")
def medications(patient_id: uuid.UUID, doctor: VerifiedDoctor, db: Db) -> care.MedicationsOut:
    authorize(db, doctor, patient_id, care.Scope.MEDICATIONS)
    return care.MedicationsOut.model_validate(
        {
            "allergies": patients.list_items(db, models.Allergy, patient_id),
            "medications": patients.list_items(db, models.Medication, patient_id),
        },
        from_attributes=True,
    )


@router.get("/patients/{patient_id}/symptoms")
def symptoms(patient_id: uuid.UUID, doctor: VerifiedDoctor, db: Db) -> list[patient.SymptomOut]:
    authorize(db, doctor, patient_id, care.Scope.SYMPTOMS)
    rows = patients.list_items(db, models.Symptom, patient_id)
    return [patient.SymptomOut.model_validate(row) for row in rows]


@router.get("/patients/{patient_id}/measurements")
def shared_measurements(
    patient_id: uuid.UUID, doctor: VerifiedDoctor, db: Db
) -> list[health.MetricOverview]:
    """Daily summaries only, never single readings."""
    authorize(db, doctor, patient_id, care.Scope.MEASUREMENTS)
    return measurements.overview(db, patient_id)


@router.get("/patients/{patient_id}/records")
def shared_records(
    patient_id: uuid.UUID, doctor: VerifiedDoctor, db: Db
) -> list[patient.ReportOut]:
    """Only the reports the patient picked."""
    consent = authorize(db, doctor, patient_id, care.Scope.REPORTS)
    chosen = set(consents.report_ids(db, consent.id))
    rows = patients.list_items(db, models.MedicalReport, patient_id)
    return [patient.ReportOut.model_validate(row) for row in rows if row.id in chosen]


@router.get(
    "/patients/{patient_id}/records/{report_id}/content",
    response_class=Response,
    responses={200: {"content": {"application/octet-stream": {}}}},
)
def shared_record_file(
    patient_id: uuid.UUID, report_id: uuid.UUID, doctor: VerifiedDoctor, caller: AnyCaller, db: Db
) -> Response:
    consent = authorize(db, doctor, patient_id, care.Scope.REPORTS)
    if report_id not in consents.report_ids(db, consent.id):
        raise AppError(403, "not_shared", "The patient has not shared this with you.")
    owner = db.get_one(models.PatientProfile, patient_id)
    report, content = records.read_file(db, owner, report_id, reader=caller.user.id)
    return Response(
        content,
        media_type=report.mime_type,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(report.filename)}"},
    )


@router.get("/claim")
def my_claim(doctor: CurrentDoctor, db: Db) -> care.ClaimOut | None:
    """The public map listing this account says is its own, if any."""
    claim = claims.mine(db, doctor.user_id)
    return care.ClaimOut.model_validate(claim) if claim else None


@router.post("/claim", status_code=201)
def claim_listing(data: care.ClaimIn, doctor: CurrentDoctor, db: Db) -> care.ClaimOut:
    """Asks a reviewer to link a public map listing to this account."""
    limit("claim", str(doctor.id), 10, 3600)
    return care.ClaimOut.model_validate(claims.make(db, doctor.user_id, data))


@router.delete("/claim", status_code=204)
def withdraw_claim(doctor: CurrentDoctor, db: Db) -> None:
    claims.withdraw(db, doctor.user_id)
