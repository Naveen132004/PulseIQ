import uuid

from fastapi import APIRouter

from app.policy.access import Db, PlatformAdmin
from app.schemas import care
from app.services import doctors, hospitals

router = APIRouter(prefix="/admin", tags=["platform administration"])


@router.get("/hospitals")
def list_hospitals(
    admin: PlatformAdmin, db: Db, status: care.HospitalStatus | None = None
) -> list[care.HospitalOut]:
    return [care.HospitalOut.model_validate(row) for row in hospitals.by_status(db, status)]


@router.post("/hospitals/{hospital_id}/decision")
def review_hospital(
    hospital_id: uuid.UUID, data: care.Decision, admin: PlatformAdmin, db: Db
) -> care.HospitalOut:
    decided = hospitals.decide(db, hospital_id, data.approve, admin.user.id)
    return care.HospitalOut.model_validate(decided)


@router.get("/doctors")
def doctors_awaiting_review(admin: PlatformAdmin, db: Db) -> list[care.PendingDoctorOut]:
    return doctors.awaiting_review(db)


@router.post("/doctors/{doctor_id}/decision")
def review_doctor(
    doctor_id: uuid.UUID, data: care.Decision, admin: PlatformAdmin, db: Db
) -> care.HospitalDoctorOut:
    decided = doctors.decide(db, doctors.get(db, doctor_id), data.approve, admin.user.id)
    return care.HospitalDoctorOut.model_validate(decided)
