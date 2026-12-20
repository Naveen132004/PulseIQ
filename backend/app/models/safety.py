"""Alerts raised by the monitoring engine, and SOS events started by the patient."""

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import Date, DateTime, ForeignKey, Index, String, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.crypto import EncryptedText
from app.models.base import Base, UUIDPrimaryKey
from app.models.patient import PatientOwned


class Alert(PatientOwned, Base):
    """One per patient per day. `evidence` holds every number the message was built from."""

    __tablename__ = "alerts"
    __table_args__ = (UniqueConstraint("patient_id", "day"),)

    day: Mapped[date] = mapped_column(Date)
    level: Mapped[str] = mapped_column(String(10))
    title: Mapped[str] = mapped_column(String(150))
    message: Mapped[str] = mapped_column(Text)
    evidence: Mapped[dict[str, Any]] = mapped_column(JSONB)
    engine_version: Mapped[str] = mapped_column(String(20))
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    feedback: Mapped[str | None] = mapped_column(String(10))


class SosEvent(PatientOwned, Base):
    """Started only by the patient pressing SOS. Nothing else in the system can create one."""

    __tablename__ = "sos_events"
    __table_args__ = (
        UniqueConstraint("patient_id", "client_event_id"),
        Index(
            "uq_sos_events_one_active",
            "patient_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
    )

    client_event_id: Mapped[uuid.UUID]
    status: Mapped[str] = mapped_column(String(10))  # active, cancelled, resolved
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    location: Mapped[str | None] = mapped_column(EncryptedText)  # "latitude,longitude"
    # The link given to helpers. Looked up by its hash; kept encrypted so the patient can see it
    # again after reloading the page.
    token: Mapped[str] = mapped_column(EncryptedText)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)


class SosAcknowledgement(UUIDPrimaryKey, Base):
    __tablename__ = "sos_acknowledgements"

    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sos_events.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
