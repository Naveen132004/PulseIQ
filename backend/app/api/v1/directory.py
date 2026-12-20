import uuid
from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Query

from app.policy.access import AnyCaller, Db
from app.schemas.accounts import Specialization
from app.schemas.care import DoctorPublic, HospitalPublic
from app.services import directory

router = APIRouter(prefix="/directory", tags=["directory"])


@router.get("/specializations")
def specializations() -> list[Specialization]:
    """Public, because the doctor registration form needs it."""
    return list(Specialization)


@router.get("/hospitals")
def hospitals(caller: AnyCaller, db: Db) -> list[HospitalPublic]:
    return [HospitalPublic.model_validate(row) for row in directory.hospitals(db)]


@router.get("/doctors")
def doctors(
    caller: AnyCaller,
    db: Db,
    q: Annotated[str | None, Query(max_length=100)] = None,
    specialization: Specialization | None = None,
    hospital_id: uuid.UUID | None = None,
) -> list[DoctorPublic]:
    return directory.search_doctors(db, q, specialization, hospital_id)


@router.get("/doctors/{doctor_id}")
def doctor(doctor_id: uuid.UUID, caller: AnyCaller, db: Db) -> DoctorPublic:
    return directory.get_doctor(db, doctor_id)


@router.get("/doctors/{doctor_id}/slots")
def slots(doctor_id: uuid.UUID, day: date, caller: AnyCaller, db: Db) -> list[datetime]:
    """Free half-hour slots on one day, in Indian Standard Time."""
    return directory.free_slots(db, doctor_id, day)
