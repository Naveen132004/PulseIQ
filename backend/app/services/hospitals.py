"""One hospital's profile, departments and doctors, and approval of hospitals."""

import uuid
from collections.abc import Sequence

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Appointment, Department, DoctorProfile, Hospital, User
from app.schemas.care import HospitalAppointment, HospitalDoctorUpdate, HospitalSummary
from app.services import audit, notices

NO_DEPARTMENT = AppError(404, "not_found", "This department doesn't exist.")


def update_profile(db: Session, hospital: Hospital, data: BaseModel) -> Hospital:
    for name, value in data.model_dump().items():
        setattr(hospital, name, value)
    db.commit()
    db.refresh(hospital)
    return hospital


def departments(db: Session, hospital_id: uuid.UUID) -> Sequence[Department]:
    query = select(Department).where(Department.hospital_id == hospital_id)
    return db.scalars(query.order_by(Department.name)).all()


def add_department(db: Session, hospital_id: uuid.UUID, name: str) -> Department:
    if len(departments(db, hospital_id)) >= 100:
        raise AppError(409, "limit_reached", "A hospital can have up to 100 departments.")
    department = Department(hospital_id=hospital_id, name=name)
    db.add(department)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(409, "duplicate", "This department already exists.") from exc
    return department


def _department(db: Session, hospital_id: uuid.UUID, department_id: uuid.UUID) -> Department:
    department = db.get(Department, department_id)
    if department is None or department.hospital_id != hospital_id:
        raise NO_DEPARTMENT
    return department


def delete_department(db: Session, hospital_id: uuid.UUID, department_id: uuid.UUID) -> None:
    db.delete(_department(db, hospital_id, department_id))
    db.commit()


def doctors(db: Session, hospital_id: uuid.UUID) -> Sequence[DoctorProfile]:
    query = select(DoctorProfile).where(DoctorProfile.hospital_id == hospital_id)
    return db.scalars(query.order_by(DoctorProfile.full_name)).all()


def update_doctor(
    db: Session, hospital_id: uuid.UUID, doctor: DoctorProfile, data: HospitalDoctorUpdate
) -> DoctorProfile:
    if data.department_id:
        _department(db, hospital_id, data.department_id)
    doctor.department_id = data.department_id
    doctor.is_active = data.is_active
    db.commit()
    db.refresh(doctor)
    return doctor


def appointments(db: Session, hospital_id: uuid.UUID) -> list[HospitalAppointment]:
    rows = db.execute(
        select(Appointment.id, Appointment.starts_at, Appointment.status, DoctorProfile.full_name)
        .join(DoctorProfile, DoctorProfile.id == Appointment.doctor_id)
        .where(DoctorProfile.hospital_id == hospital_id)
        .order_by(Appointment.starts_at.desc())
        .limit(200)
    )
    return [
        HospitalAppointment(id=i, starts_at=at, status=status, doctor_name=name)
        for i, at, status, name in rows
    ]


def summary(db: Session, hospital_id: uuid.UUID) -> HospitalSummary:
    """Counts only. Nothing here identifies a patient."""
    team = doctors(db, hospital_id)
    by_status = db.execute(
        select(Appointment.status, func.count())
        .join(DoctorProfile, DoctorProfile.id == Appointment.doctor_id)
        .where(DoctorProfile.hospital_id == hospital_id)
        .group_by(Appointment.status)
    )
    return HospitalSummary(
        doctors=len(team),
        verified_doctors=sum(d.verification_status == "verified" for d in team),
        departments=len(departments(db, hospital_id)),
        appointments={status: count for status, count in by_status},
    )


def by_status(db: Session, status: str | None) -> Sequence[Hospital]:
    """Leaves out sign-ups whose email address nobody has confirmed."""
    query = (
        select(Hospital)
        .join(User, User.id == Hospital.admin_user_id)
        .where(~User.signup_pending)
        .order_by(Hospital.created_at)
        .limit(200)
    )
    return db.scalars(query.where(Hospital.status == status) if status else query).all()


def decide(db: Session, hospital_id: uuid.UUID, approve: bool, reviewer: uuid.UUID) -> Hospital:
    hospital = db.get(Hospital, hospital_id)
    if hospital is None:
        raise AppError(404, "not_found", "This hospital doesn't exist.")
    hospital.status = "approved" if approve else "rejected"
    audit.record(db, f"hospital.{hospital.status}", reviewer, hospital.id)
    decision = "approved. Patients can now see it" if approve else "not approved"
    notices.tell(db, hospital.admin_user_id, "account", f"Your hospital was {decision}.")
    db.commit()
    db.refresh(hospital)
    return hospital
