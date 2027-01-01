"""Who may call what. Every protected endpoint depends on one of these."""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db, get_engine
from app.core.errors import AppError
from app.core.security import read_access_token
from app.models import DoctorProfile, Hospital, PatientProfile, RoleCode, User
from app.services.accounts import user_for_claims

Db = Annotated[Session, Depends(get_db)]
_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class Caller:
    user: User
    session_id: uuid.UUID


def current_caller(
    db: Db, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]
) -> Caller:
    claims = read_access_token(credentials.credentials) if credentials else None
    user = user_for_claims(db, claims) if claims else None
    if claims is None or user is None:
        raise AppError(401, "unauthenticated", "Log in to continue.")
    return Caller(user, claims.session_id)


def patient_for_token(token: str) -> uuid.UUID:
    """The same checks as CurrentPatient, for a WebSocket, which has no Authorization header."""
    with Session(get_engine()) as db:
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
        caller = confirmed_caller(current_caller(db, credentials))
        return current_patient(db, require_role(RoleCode.PATIENT)(caller)).id


# Also lets in a new account whose email is not confirmed: only for managing the account itself.
SignedIn = Annotated[Caller, Depends(current_caller)]


def confirmed_caller(caller: SignedIn) -> Caller:
    if caller.user.signup_pending:
        raise AppError(403, "email_not_confirmed", "Enter the code we sent to your email first.")
    return caller


AnyCaller = Annotated[Caller, Depends(confirmed_caller)]


def require_role(role: RoleCode) -> Callable[[Caller], Caller]:
    def check(caller: AnyCaller) -> Caller:
        if caller.user.role != role:
            raise AppError(403, "forbidden", "Your account can't use this feature.")
        return caller

    return check


def current_patient(
    db: Db, caller: Annotated[Caller, Depends(require_role(RoleCode.PATIENT))]
) -> PatientProfile:
    """The patient comes from the session, never from a request parameter."""
    return db.scalars(select(PatientProfile).where(PatientProfile.user_id == caller.user.id)).one()


CurrentPatient = Annotated[PatientProfile, Depends(current_patient)]


def current_doctor(
    db: Db, caller: Annotated[Caller, Depends(require_role(RoleCode.DOCTOR))]
) -> DoctorProfile:
    return db.scalars(select(DoctorProfile).where(DoctorProfile.user_id == caller.user.id)).one()


CurrentDoctor = Annotated[DoctorProfile, Depends(current_doctor)]


def verified_doctor(doctor: CurrentDoctor) -> DoctorProfile:
    """Unverified doctors can only complete their profile."""
    if doctor.verification_status != "verified" or not doctor.is_active:
        raise AppError(403, "not_verified", "Available once your registration is verified.")
    return doctor


VerifiedDoctor = Annotated[DoctorProfile, Depends(verified_doctor)]


def current_hospital(
    db: Db, caller: Annotated[Caller, Depends(require_role(RoleCode.HOSPITAL_ADMIN))]
) -> Hospital:
    """Always the caller's own hospital, so one hospital can never act on another."""
    return db.scalars(select(Hospital).where(Hospital.admin_user_id == caller.user.id)).one()


CurrentHospital = Annotated[Hospital, Depends(current_hospital)]


def approved_hospital(hospital: CurrentHospital) -> Hospital:
    if hospital.status != "approved":
        raise AppError(403, "not_approved", "Available once your hospital is approved.")
    return hospital


ApprovedHospital = Annotated[Hospital, Depends(approved_hospital)]
PlatformAdmin = Annotated[Caller, Depends(require_role(RoleCode.PLATFORM_ADMIN))]
