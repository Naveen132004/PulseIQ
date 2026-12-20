"""SOS. An event exists only because the patient pressed the button.

This package must never import the monitoring engine or the assistant; a test enforces it.
PulseIQ does not call emergency services or send messages by itself. It gives the patient a
one-tap call to 112, their contacts, and a link they can send to people they trust.
"""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import PatientProfile, SosAcknowledgement, SosEvent
from app.schemas.safety import Helper, SosIn, SosOut, SosPublic
from app.services import audit

LINK_LIFETIME_AFTER_END = timedelta(hours=24)
MAX_HELPERS = 20
NOT_FOUND = AppError(404, "not_found", "This SOS doesn't exist.")
LINK_GONE = AppError(404, "not_found", "This link is not valid or has expired.")


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _helpers(db: Session, event_id: uuid.UUID) -> list[Helper]:
    rows = db.scalars(
        select(SosAcknowledgement)
        .where(SosAcknowledgement.event_id == event_id)
        .order_by(SosAcknowledgement.created_at)
    )
    return [Helper(name=row.name, at=row.created_at) for row in rows]


def _out(db: Session, event: SosEvent) -> SosOut:
    return SosOut(
        id=event.id,
        status=event.status,
        started_at=event.started_at,
        ended_at=event.ended_at,
        has_location=event.location is not None,
        token=event.token,
        acknowledged_by=_helpers(db, event.id),
    )


def _find(db: Session, patient_id: uuid.UUID, *conditions: object) -> SosEvent | None:
    return db.scalar(select(SosEvent).where(SosEvent.patient_id == patient_id, *conditions))  # type: ignore[arg-type]


def start(db: Session, patient: PatientProfile, data: SosIn) -> SosOut:
    """Starts an SOS, or returns the one already running. A repeated request never starts two."""
    same = SosEvent.client_event_id == data.client_event_id
    found = _find(db, patient.id, same) or _find(db, patient.id, SosEvent.status == "active")
    if found:
        return _out(db, found)
    token = secrets.token_urlsafe(32)
    event = SosEvent(
        client_event_id=data.client_event_id,
        status="active",
        location=None if data.latitude is None else f"{data.latitude},{data.longitude}",
        token=token,
        token_hash=_hash(token),
    )
    event.patient_id = patient.id
    db.add(event)
    try:
        db.flush()
    except IntegrityError:  # two requests at the same moment: use the one that won
        db.rollback()
        winner = _find(db, patient.id, same) or _find(db, patient.id, SosEvent.status == "active")
        if winner is None:
            raise
        return _out(db, winner)
    audit.record(db, "sos.started", patient.user_id, event.id)
    db.commit()
    db.refresh(event)
    return _out(db, event)


def history(db: Session, patient_id: uuid.UUID) -> list[SosOut]:
    """Newest first. An active SOS, if there is one, is always first."""
    query = select(SosEvent).where(SosEvent.patient_id == patient_id)
    events = db.scalars(query.order_by(SosEvent.started_at.desc()).limit(20))
    return [_out(db, event) for event in events]


def end(db: Session, patient: PatientProfile, event_id: uuid.UUID, status: str) -> SosOut:
    event = _find(db, patient.id, SosEvent.id == event_id)
    if event is None:
        raise NOT_FOUND
    if event.status != "active":
        raise AppError(409, "wrong_status", "This SOS has already ended.")
    event.status = status
    event.ended_at = datetime.now(UTC)
    audit.record(db, f"sos.{status}", patient.user_id, event.id)
    db.commit()
    db.refresh(event)
    return _out(db, event)


def _by_token(db: Session, token: str) -> SosEvent:
    event = db.scalar(select(SosEvent).where(SosEvent.token_hash == _hash(token)))
    expired = (
        event is not None
        and event.ended_at is not None
        and event.ended_at < datetime.now(UTC) - LINK_LIFETIME_AFTER_END
    )
    if event is None or expired:
        raise LINK_GONE
    return event


def public_view(db: Session, token: str) -> SosPublic:
    event = _by_token(db, token)
    patient = db.get_one(PatientProfile, event.patient_id)
    latitude, longitude = (
        (float(part) for part in event.location.split(",")) if event.location else (None, None)
    )
    return SosPublic(
        patient_name=patient.full_name,
        status=event.status,
        started_at=event.started_at,
        ended_at=event.ended_at,
        latitude=latitude,
        longitude=longitude,
        acknowledged_by=_helpers(db, event.id),
    )


def acknowledge(db: Session, token: str, name: str) -> SosPublic:
    event = _by_token(db, token)
    if event.status != "active":
        raise AppError(409, "wrong_status", "This SOS has already ended.")
    helpers = _helpers(db, event.id)
    if len(helpers) >= MAX_HELPERS:
        raise AppError(409, "limit_reached", "Enough people have already answered.")
    if name not in {helper.name for helper in helpers}:
        db.add(SosAcknowledgement(event_id=event.id, name=name))
        db.commit()
    return public_view(db, token)
