"""Phones and sensors a patient has connected, and what each sync brought."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.patient import PatientOwned


class DeviceConnection(PatientOwned, Base):
    """One connected phone or heart-rate sensor.

    A phone gets its own token, which can only send readings. It can't read anything back.
    """

    __tablename__ = "device_connections"

    kind: Mapped[str] = mapped_column(String(20))  # "health_connect" or "bluetooth"
    label: Mapped[str] = mapped_column(String(60))
    status: Mapped[str] = mapped_column(String(12))  # "waiting", "connected", "disconnected"
    # Only hashes are kept. The code works once and for a few minutes.
    code_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    code_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    token_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    # The kinds of reading the owner allowed on the phone, as last reported by the app.
    permissions: Mapped[list[str]] = mapped_column(JSONB, server_default="[]")
    background: Mapped[bool] = mapped_column(Boolean, server_default="false")
    connected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    disconnected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(String(30))


class SyncRun(PatientOwned, Base):
    """What one sync contained."""

    __tablename__ = "sync_runs"

    connection_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("device_connections.id", ondelete="CASCADE"), index=True
    )
    trigger: Mapped[str] = mapped_column(String(12))  # "manual", "background" or "stream"
    error: Mapped[str | None] = mapped_column(String(30))
    received: Mapped[int] = mapped_column(Integer, server_default="0")
    added: Mapped[int] = mapped_column(Integer, server_default="0")
    updated: Mapped[int] = mapped_column(Integer, server_default="0")
    duplicates: Mapped[int] = mapped_column(Integer, server_default="0")
    removed: Mapped[int] = mapped_column(Integer, server_default="0")
    rejected: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    origins: Mapped[list[str]] = mapped_column(JSONB, server_default="[]")
    first_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
