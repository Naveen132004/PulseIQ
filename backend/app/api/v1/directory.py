import uuid
from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Query

from app.core.rate_limit import limit
from app.integrations import places
from app.policy.access import AnyCaller, Db
from app.schemas.accounts import Specialization
from app.schemas.care import (
    DirectorySummary,
    DoctorPublic,
    HospitalDetail,
    HospitalPublic,
    NearbyIn,
    OutsideIn,
    OutsidePlaces,
    Town,
    TownIn,
)
from app.services import directory, outside

router = APIRouter(prefix="/directory", tags=["directory"])
Text = Annotated[str | None, Query(max_length=100)]


@router.get("/specializations")
def specializations() -> list[Specialization]:
    """Public, because the doctor registration form needs it."""
    return list(Specialization)


@router.get("/summary")
def summary(caller: AnyCaller, db: Db) -> DirectorySummary:
    return directory.summary(db, places.configured(), places.can_find_towns())


@router.get("/hospitals")
def hospitals(caller: AnyCaller, db: Db, q: Text = None, city: Text = None) -> list[HospitalPublic]:
    """Hospitals registered and approved on PulseIQ."""
    return directory.hospitals(db, q, city)


@router.post("/hospitals/nearby")
def hospitals_nearby(data: NearbyIn, caller: AnyCaller, db: Db) -> list[HospitalPublic]:
    """Registered hospitals near a position, nearest first. The position isn't stored."""
    return directory.hospitals_near(db, data)


@router.post("/outside")
def places_outside(data: OutsideIn, caller: AnyCaller, db: Db) -> OutsidePlaces:
    """Hospitals, or clinics and doctors, on a public map. None can be booked through PulseIQ."""
    limit("places", str(caller.user.id), 20, 600)
    return outside.near(db, data)


@router.post("/towns")
def towns(data: TownIn, caller: AnyCaller, db: Db) -> list[Town]:
    """Positions of Indian towns and areas with this name, for a search without GPS."""
    limit("towns", str(caller.user.id), 20, 600)
    return outside.towns(db, data.name)


@router.get("/hospitals/{hospital_id}")
def hospital(hospital_id: uuid.UUID, caller: AnyCaller, db: Db) -> HospitalDetail:
    return directory.get_hospital(db, hospital_id)


@router.get("/doctors")
def doctors(
    caller: AnyCaller,
    db: Db,
    q: Text = None,
    specialization: Specialization | None = None,
    hospital_id: uuid.UUID | None = None,
    city: Text = None,
    max_fee: Annotated[int | None, Query(ge=0, le=100_000)] = None,
    within_days: Annotated[int | None, Query(ge=0, le=60)] = None,
    sort: directory.Sort = "name",
) -> list[DoctorPublic]:
    """Verified doctors. `q` looks in the name, specialization, hospital, department and city."""
    return directory.search_doctors(
        db, q, specialization, hospital_id, city, max_fee, within_days, sort
    )


@router.get("/doctors/{doctor_id}")
def doctor(doctor_id: uuid.UUID, caller: AnyCaller, db: Db) -> DoctorPublic:
    return directory.get_doctor(db, doctor_id)


@router.get("/doctors/{doctor_id}/slots")
def slots(doctor_id: uuid.UUID, day: date, caller: AnyCaller, db: Db) -> list[datetime]:
    """Free half-hour slots on one day, in Indian Standard Time."""
    return directory.free_slots(db, doctor_id, day)
