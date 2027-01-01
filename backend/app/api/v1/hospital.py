import uuid

from fastapi import APIRouter

from app.core.rate_limit import limit
from app.policy.access import AnyCaller, ApprovedHospital, CurrentHospital, Db
from app.schemas import care
from app.services import claims, doctors, hospitals

router = APIRouter(prefix="/hospital", tags=["hospital"])


@router.get("/profile")
def read_profile(hospital: CurrentHospital) -> care.HospitalOut:
    return care.HospitalOut.model_validate(hospital)


@router.put("/profile")
def update_profile(data: care.HospitalIn, hospital: CurrentHospital, db: Db) -> care.HospitalOut:
    return care.HospitalOut.model_validate(hospitals.update_profile(db, hospital, data))


@router.get("/departments")
def list_departments(hospital: CurrentHospital, db: Db) -> list[care.DepartmentOut]:
    rows = hospitals.departments(db, hospital.id)
    return [care.DepartmentOut.model_validate(row) for row in rows]


@router.post("/departments", status_code=201)
def add_department(
    data: care.DepartmentIn, hospital: CurrentHospital, db: Db
) -> care.DepartmentOut:
    created = hospitals.add_department(db, hospital.id, data.name)
    return care.DepartmentOut.model_validate(created)


@router.delete("/departments/{department_id}", status_code=204)
def delete_department(department_id: uuid.UUID, hospital: CurrentHospital, db: Db) -> None:
    hospitals.delete_department(db, hospital.id, department_id)


@router.get("/doctors")
def list_doctors(hospital: ApprovedHospital, db: Db) -> list[care.HospitalDoctorOut]:
    """Doctors who chose this hospital in their profile."""
    rows = hospitals.doctors(db, hospital.id)
    return [care.HospitalDoctorOut.model_validate(row) for row in rows]


@router.put("/doctors/{doctor_id}")
def update_doctor(
    doctor_id: uuid.UUID, data: care.HospitalDoctorUpdate, hospital: ApprovedHospital, db: Db
) -> care.HospitalDoctorOut:
    doctor = doctors.get(db, doctor_id, hospital.id)
    updated = hospitals.update_doctor(db, hospital.id, doctor, data)
    return care.HospitalDoctorOut.model_validate(updated)


@router.post("/doctors/{doctor_id}/decision")
def review_doctor(
    doctor_id: uuid.UUID,
    data: care.Decision,
    hospital: ApprovedHospital,
    caller: AnyCaller,
    db: Db,
) -> care.HospitalDoctorOut:
    doctor = doctors.get(db, doctor_id, hospital.id)
    decided = doctors.decide(db, doctor, data.approve, caller.user.id)
    return care.HospitalDoctorOut.model_validate(decided)


@router.get("/appointments")
def list_appointments(hospital: ApprovedHospital, db: Db) -> list[care.HospitalAppointment]:
    return hospitals.appointments(db, hospital.id)


@router.get("/summary")
def summary(hospital: ApprovedHospital, db: Db) -> care.HospitalSummary:
    return hospitals.summary(db, hospital.id)


@router.get("/claim")
def my_claim(hospital: CurrentHospital, db: Db) -> care.ClaimOut | None:
    """The public map listing this account says is its own, if any."""
    claim = claims.mine(db, hospital.admin_user_id)
    return care.ClaimOut.model_validate(claim) if claim else None


@router.post("/claim", status_code=201)
def claim_listing(data: care.ClaimIn, hospital: CurrentHospital, db: Db) -> care.ClaimOut:
    """Asks a reviewer to link a public map listing to this account."""
    limit("claim", str(hospital.id), 10, 3600)
    return care.ClaimOut.model_validate(claims.make(db, hospital.admin_user_id, data))


@router.delete("/claim", status_code=204)
def withdraw_claim(hospital: CurrentHospital, db: Db) -> None:
    claims.withdraw(db, hospital.admin_user_id)
