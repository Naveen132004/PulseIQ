"""A registered hospital or doctor claims their place on the public map.

The account always comes first and is made by its owner. PulseIQ never makes one from the map.
"""

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.integrations import places
from app.models import DoctorProfile, Hospital, ListingClaim, User
from app.schemas.care import ClaimIn, ClaimReview
from app.services import audit, notices

OPEN = ("pending", "approved")


def mine(db: Session, user_id: uuid.UUID) -> ListingClaim | None:
    """The newest claim, so a refused one is still explained."""
    query = select(ListingClaim).where(ListingClaim.user_id == user_id)
    return db.scalar(query.order_by(ListingClaim.created_at.desc()).limit(1))


def make(db: Session, user_id: uuid.UUID, data: ClaimIn) -> ListingClaim:
    if not places.configured():
        raise AppError(404, "not_configured", "Map places aren't set up here.")
    claim = mine(db, user_id)
    if claim and claim.status in OPEN:
        raise AppError(409, "already_claimed", "Withdraw your current claim first.")
    db.commit()
    try:
        place = places.one(data.place_ref)
    except places.PlacesUnavailable as exc:
        message = "The map service isn't answering right now. Try again in a minute."
        raise AppError(503, "places_unavailable", message) from exc
    if place is None:
        raise AppError(404, "not_found", "This place isn't on the map any more.")
    created = ListingClaim(
        user_id=user_id,
        place_ref=data.place_ref,
        place_name=place["name"],
        place_address=place["address"],
        latitude=place["latitude"],
        longitude=place["longitude"],
        proof=data.proof,
        status="pending",
    )
    db.add(created)
    audit.record(db, "listing.claimed", user_id)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(409, "already_claimed", "Withdraw your current claim first.") from exc
    db.refresh(created)
    return created


def withdraw(db: Session, user_id: uuid.UUID) -> None:
    claim = mine(db, user_id)
    if claim is None or claim.status not in OPEN:
        raise AppError(404, "not_found", "You have no open claim.")
    db.delete(claim)
    audit.record(db, "listing.withdrawn", user_id)
    db.commit()


def waiting(db: Session) -> list[ClaimReview]:
    rows = db.execute(
        select(ListingClaim, Hospital, DoctorProfile)
        .outerjoin(Hospital, Hospital.admin_user_id == ListingClaim.user_id)
        .outerjoin(DoctorProfile, DoctorProfile.user_id == ListingClaim.user_id)
        .where(ListingClaim.status == "pending")
        .order_by(ListingClaim.created_at)
        .limit(200)
    )
    return [
        ClaimReview(
            id=claim.id,
            place_ref=claim.place_ref,
            place_name=claim.place_name,
            place_address=claim.place_address,
            status="pending",
            created_at=claim.created_at,
            proof=claim.proof,
            account_name=hospital.name if hospital else doctor.full_name if doctor else "Unknown",
            account_kind="hospital" if hospital else "doctor",
            account_ready=_ready(hospital, doctor),
        )
        for claim, hospital, doctor in rows
    ]


def _ready(hospital: Hospital | None, doctor: DoctorProfile | None) -> bool:
    if hospital:
        return hospital.status == "approved"
    return doctor is not None and doctor.verification_status == "verified"


def decide(db: Session, claim_id: uuid.UUID, approve: bool, reviewer: uuid.UUID) -> None:
    claim = db.get(ListingClaim, claim_id)
    if claim is None or claim.status != "pending":
        raise AppError(404, "not_found", "This claim is no longer waiting.")
    hospital = db.scalar(select(Hospital).where(Hospital.admin_user_id == claim.user_id))
    doctor = db.scalar(select(DoctorProfile).where(DoctorProfile.user_id == claim.user_id))
    if approve and not _ready(hospital, doctor):
        raise AppError(409, "account_not_reviewed", "Approve the account itself first.")
    claim.status = "approved" if approve else "rejected"
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(409, "duplicate", "Someone else already owns this listing.") from exc
    audit.record(db, f"listing.{claim.status}", reviewer, claim.id)
    result = "approved" if approve else "not approved"
    message = f'Your claim on the map listing "{claim.place_name}" was {result}.'
    notices.tell(db, claim.user_id, "account", message)
    db.commit()


Owner = tuple[uuid.UUID | None, uuid.UUID | None]


def owners(db: Session, refs: Sequence[str]) -> dict[str, Owner]:
    """Places whose approved claim belongs to an account that patients can see now."""
    rows = db.execute(
        select(ListingClaim.place_ref, Hospital, DoctorProfile)
        .join(User, User.id == ListingClaim.user_id)
        .outerjoin(Hospital, Hospital.admin_user_id == ListingClaim.user_id)
        .outerjoin(DoctorProfile, DoctorProfile.user_id == ListingClaim.user_id)
        .where(ListingClaim.place_ref.in_(refs), ListingClaim.status == "approved", User.is_active)
    )
    return {
        ref: (hospital.id if hospital else None, doctor.id if doctor else None)
        for ref, hospital, doctor in rows
        if _ready(hospital, doctor) and (doctor is None or doctor.is_active)
    }
