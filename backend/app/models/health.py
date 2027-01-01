"""Readings imported from a watch or phone, their daily summaries, and lifestyle logs."""

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPrimaryKey
from app.models.patient import PatientOwned


class HealthImport(PatientOwned, Base):
    """What one uploaded export contained. The uploaded file itself is not kept."""

    __tablename__ = "health_imports"

    source: Mapped[str] = mapped_column(String(30))
    records_seen: Mapped[int] = mapped_column(Integer)
    added: Mapped[int] = mapped_column(Integer)
    duplicates: Mapped[int] = mapped_column(Integer)
    unsupported: Mapped[int] = mapped_column(Integer)
    rejected: Mapped[dict[str, Any]] = mapped_column(JSONB)
    first_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Measurement(UUIDPrimaryKey, Base):
    """One reading that passed the import checks. The same reading can't be stored twice."""

    __tablename__ = "measurements"
    __table_args__ = (
        UniqueConstraint("patient_id", "metric", "start_at", "end_at", "source"),
        Index("ix_measurements_patient_metric_day", "patient_id", "metric", "local_day"),
        Index("ix_measurements_connection_record", "connection_id", "external_id"),
    )

    patient_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("patient_profiles.id", ondelete="CASCADE")
    )
    metric: Mapped[str] = mapped_column(String(30))
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # The calendar day where the reading was taken, from the reading's own UTC offset.
    local_day: Mapped[date] = mapped_column(Date)
    value: Mapped[float] = mapped_column(Float)
    # "watch", "phone", "other", or "manual" for one entered by hand.
    # The device's name is not kept: it usually holds a person's name.
    source: Mapped[str] = mapped_column(String(10))
    detail: Mapped[str | None] = mapped_column(String(20))  # sleep stage
    # Empty for uploaded exports and readings entered by hand.
    connection_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("device_connections.id", ondelete="CASCADE")
    )
    # The app that recorded it, such as com.sec.android.app.shealth, and that app's record ID.
    origin: Mapped[str | None] = mapped_column(String(100))
    external_id: Mapped[str | None] = mapped_column(String(80))
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DailySummary(Base):
    """One value per metric per day, rebuilt from the readings after every import."""

    __tablename__ = "daily_summaries"

    patient_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("patient_profiles.id", ondelete="CASCADE"), primary_key=True
    )
    metric: Mapped[str] = mapped_column(String(30), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    value: Mapped[float] = mapped_column(Float)
    low: Mapped[float] = mapped_column(Float)
    high: Mapped[float] = mapped_column(Float)
    samples: Mapped[int] = mapped_column(Integer)
    quality: Mapped[str] = mapped_column(String(10))  # "ok" or "partial"
    by_hand: Mapped[bool] = mapped_column(Boolean, server_default="false")


class LifestyleLog(PatientOwned, Base):
    """Water, meals, activity and sleep that the patient enters by hand."""

    __tablename__ = "lifestyle_logs"
    __table_args__ = (Index("ix_lifestyle_logs_patient_day", "patient_id", "local_day"),)

    kind: Mapped[str] = mapped_column(String(10))
    logged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    local_day: Mapped[date] = mapped_column(Date)
    amount: Mapped[float | None] = mapped_column(Float)  # ml, kcal or minutes, by kind
    label: Mapped[str | None] = mapped_column(String(200))
    detail: Mapped[str | None] = mapped_column(String(20))
    # Only for meals, and only when the patient knows them.
    protein_g: Mapped[float | None] = mapped_column(Float)
    carbs_g: Mapped[float | None] = mapped_column(Float)
    fat_g: Mapped[float | None] = mapped_column(Float)


class WellnessSettings(Base):
    """Daily goals the patient chose, their diet, and what a doctor told them to limit."""

    __tablename__ = "wellness_settings"

    patient_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("patient_profiles.id", ondelete="CASCADE"), primary_key=True
    )
    calories: Mapped[int | None] = mapped_column(Integer)
    protein_g: Mapped[int | None] = mapped_column(Integer)
    carbs_g: Mapped[int | None] = mapped_column(Integer)
    fat_g: Mapped[int | None] = mapped_column(Integer)
    water_ml: Mapped[int | None] = mapped_column(Integer)
    activity_minutes: Mapped[int | None] = mapped_column(Integer)
    sleep_minutes: Mapped[int | None] = mapped_column(Integer)
    diet: Mapped[str | None] = mapped_column(String(20))
    limited_by_doctor: Mapped[list[str]] = mapped_column(JSONB, default=list)
    suggestions: Mapped[bool] = mapped_column(Boolean, default=True)
