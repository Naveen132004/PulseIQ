"""Registration, login and session lifecycle."""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import (
    AccessClaims,
    create_access_token,
    hash_password,
    hash_token,
    new_refresh_token,
    verify_password,
)
from app.models import (
    Base,
    DoctorProfile,
    Hospital,
    PatientProfile,
    RoleCode,
    User,
    UserSession,
)
from app.schemas.accounts import (
    PRIVACY_VERSION,
    Register,
    RegisterDoctor,
    RegisterHospital,
    RegisterPatient,
    SessionOut,
)
from app.services import audit

REUSE_GRACE = timedelta(seconds=10)
SESSION_ENDED = AppError(401, "unauthenticated", "Your session has ended. Log in again.")


@dataclass(frozen=True)
class Tokens:
    access: str
    refresh: str


def _issue(db: Session, user: User, family: uuid.UUID, user_agent: str | None) -> Tokens:
    refresh, token_hash = new_refresh_token()
    now = datetime.now(UTC)
    db.add(
        UserSession(
            user_id=user.id,
            family=family,
            token_hash=token_hash,
            user_agent=user_agent[:200] if user_agent else None,
            created_at=now,
            expires_at=now + timedelta(days=get_settings().refresh_token_days),
        )
    )
    return Tokens(create_access_token(AccessClaims(user.id, family)), refresh)


def _register(
    db: Session,
    role: RoleCode,
    data: Register,
    user_agent: str | None,
    make_profile: Callable[[uuid.UUID], Base],
) -> Tokens:
    user = User(
        role=role,
        email=data.email,
        password_hash=hash_password(data.password),
        privacy_version=PRIVACY_VERSION,
        privacy_accepted_at=datetime.now(UTC),
        signup_pending=True,
    )
    # A sign-up nobody confirmed holds nothing and must not block the address's real owner.
    db.execute(delete(User).where(User.email == data.email, User.signup_pending))
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(409, "email_taken", "An account with this email already exists.") from exc
    db.add(make_profile(user.id))
    audit.record(db, "account.registered", user.id)
    tokens = _issue(db, user, uuid.uuid4(), user_agent)
    db.commit()
    return tokens


def register_patient(db: Session, data: RegisterPatient, user_agent: str | None) -> Tokens:
    return _register(
        db,
        RoleCode.PATIENT,
        data,
        user_agent,
        lambda user_id: PatientProfile(
            user_id=user_id,
            full_name=data.full_name,
            date_of_birth=data.date_of_birth,
            gender=data.gender,
        ),
    )


def register_doctor(db: Session, data: RegisterDoctor, user_agent: str | None) -> Tokens:
    """The doctor starts unverified and is hidden from patients until a reviewer approves."""
    fields = data.model_dump(include={"full_name", "specialization", "registration_no", "council"})
    return _register(
        db,
        RoleCode.DOCTOR,
        data,
        user_agent,
        lambda user_id: DoctorProfile(user_id=user_id, **fields),
    )


def register_hospital(db: Session, data: RegisterHospital, user_agent: str | None) -> Tokens:
    """The hospital starts pending and is hidden until a platform administrator approves."""
    return _register(
        db,
        RoleCode.HOSPITAL_ADMIN,
        data,
        user_agent,
        lambda user_id: Hospital(
            admin_user_id=user_id,
            name=data.hospital_name,
            address=data.address,
            city=data.city,
            phone=data.phone,
        ),
    )


KINDS = {
    RoleCode.PATIENT: "patient",
    RoleCode.DOCTOR: "doctor",
    RoleCode.HOSPITAL_ADMIN: "hospital",
}


def login(
    db: Session, email: str, password: str, user_agent: str | None, chosen: str | None = None
) -> Tokens:
    user = db.scalar(select(User).where(User.email == email))
    valid = verify_password(password, user.password_hash if user else None)
    if not user or not valid or not user.is_active:
        audit.record(db, "login.failed", user.id if user else None)
        db.commit()
        raise AppError(401, "invalid_credentials", "The email or password is incorrect.")
    # Only someone who knows the password is told which kind of account it is.
    kind = KINDS.get(RoleCode(user.role))
    if chosen and kind and chosen != user.role:
        raise AppError(
            409, "other_kind", f"This is a {kind} account. Choose {kind.capitalize()} above."
        )
    audit.record(db, "login.succeeded", user.id)
    tokens = _issue(db, user, uuid.uuid4(), user_agent)
    db.commit()
    return tokens


def refresh(db: Session, token: str, user_agent: str | None) -> Tokens:
    """Each refresh token works once. Later reuse means a copy exists, so the session ends."""
    session = db.scalar(
        select(UserSession).where(UserSession.token_hash == hash_token(token)).with_for_update()
    )
    if session is None:
        raise SESSION_ENDED
    now = datetime.now(UTC)
    if session.revoked_at is not None and not _just_rotated(db, session, now):
        end_session(db, session.user_id, session.family, action="session.token_reused")
        raise SESSION_ENDED
    user = db.get_one(User, session.user_id)
    if session.expires_at <= now or not user.is_active:
        raise SESSION_ENDED
    session.revoked_at = session.revoked_at or now
    tokens = _issue(db, user, session.family, user_agent)
    db.commit()
    return tokens


def _just_rotated(db: Session, session: UserSession, now: datetime) -> bool:
    """Two tabs, or a reload before the new cookie arrives, can send the same token twice.

    Allowed for a few seconds, and only while the session is still open.
    """
    if session.revoked_at is None or now - session.revoked_at > REUSE_GRACE:
        return False
    still_open = select(UserSession.id).where(
        UserSession.family == session.family, UserSession.revoked_at.is_(None)
    )
    return db.scalar(still_open.limit(1)) is not None


def end_session(
    db: Session,
    user_id: uuid.UUID,
    family: uuid.UUID | None = None,
    action: str = "session.ended",
) -> None:
    """Ends one session, or all of them when no family is given."""
    query = update(UserSession).where(
        UserSession.user_id == user_id, UserSession.revoked_at.is_(None)
    )
    if family:
        query = query.where(UserSession.family == family)
    db.execute(query.values(revoked_at=datetime.now(UTC)))
    audit.record(db, action, user_id, family)
    db.commit()


def user_for_claims(db: Session, claims: AccessClaims) -> User | None:
    """Checked on every request, so logging out takes effect immediately."""
    return db.scalar(
        select(User)
        .join(UserSession, UserSession.user_id == User.id)
        .where(
            User.id == claims.user_id,
            User.is_active,
            UserSession.family == claims.session_id,
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > datetime.now(UTC),
        )
    )


def list_sessions(db: Session, user: User, current: uuid.UUID) -> list[SessionOut]:
    rows = db.scalars(
        select(UserSession)
        .where(
            UserSession.user_id == user.id,
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > datetime.now(UTC),
        )
        .order_by(UserSession.created_at)
    )
    # One session can briefly hold several live tokens; show it once, with its latest use.
    latest = {row.family: row for row in rows}
    return [
        SessionOut(
            id=row.family,
            user_agent=row.user_agent,
            last_used_at=row.created_at,
            current=row.family == current,
        )
        for row in reversed(latest.values())
    ]
