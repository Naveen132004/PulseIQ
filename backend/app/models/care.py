"""Hospitals, doctors, appointments, and the consents that control what doctors can read."""

import uuid
from datetime import date, datetime, time

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.core.crypto import EncryptedText
from app.models.base import Base, Timestamps, UUIDPrimaryKey


class Hospital(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "hospitals"

    admin_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    name: Mapped[str] = mapped_column(String(150))
    address: Mapped[str] = mapped_column(String(300))
    city: Mapped[str] = mapped_column(String(80))
    phone: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(10), server_default="pending")


class Department(UUIDPrimaryKey, Base):
    __tablename__ = "departments"
    __table_args__ = (UniqueConstraint("hospital_id", "name"),)

    hospital_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hospitals.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(80))


class DoctorProfile(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "doctor_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    full_name: Mapped[str] = mapped_column(String(120))
    specialization: Mapped[str] = mapped_column(String(40), index=True)
    qualifications: Mapped[str | None] = mapped_column(String(200))
    years_experience: Mapped[int | None] = mapped_column(SmallInteger)
    bio: Mapped[str | None] = mapped_column(Text)
    registration_no: Mapped[str] = mapped_column(String(40))
    council: Mapped[str] = mapped_column(String(120))
    hospital_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("hospitals.id", ondelete="SET NULL"), index=True
    )
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("departments.id", ondelete="SET NULL")
    )
    # pending, verified or rejected. PulseIQ records a reviewer's decision; it does not
    # check the number against a medical council.
    verification_status: Mapped[str] = mapped_column(String(10), server_default="pending")
    is_active: Mapped[bool] = mapped_column(default=True, server_default="true")


class AvailabilityRule(UUIDPrimaryKey, Base):
    """Weekly consulting hours in Indian Standard Time. Monday is 0."""

    __tablename__ = "availability_rules"

    doctor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("doctor_profiles.id", ondelete="CASCADE"), index=True
    )
    weekday: Mapped[int] = mapped_column(SmallInteger)
    start_time: Mapped[time]
    end_time: Mapped[time]


class Appointment(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "appointments"
    __table_args__ = (
        # The database, not the application, guarantees a slot is booked once.
        Index(
            "uq_appointments_live_slot",
            "doctor_id",
            "starts_at",
            unique=True,
            postgresql_where=text("status IN ('requested', 'accepted')"),
        ),
    )

    patient_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True
    )
    doctor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("doctor_profiles.id", ondelete="CASCADE"), index=True
    )
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(10), server_default="requested")
    reason: Mapped[str | None] = mapped_column(EncryptedText)


class Consultation(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "consultations"

    appointment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("appointments.id", ondelete="CASCADE"), unique=True
    )
    notes: Mapped[str] = mapped_column(EncryptedText)
    recommendations: Mapped[str | None] = mapped_column(EncryptedText)
    prescription: Mapped[str | None] = mapped_column(EncryptedText)
    follow_up_on: Mapped[date | None]


class Consent(UUIDPrimaryKey, Base):
    """A patient's permission for one doctor to read named categories until it expires."""

    __tablename__ = "consents"

    patient_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True
    )
    doctor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("doctor_profiles.id", ondelete="CASCADE"), index=True
    )
    scopes: Mapped[list[str]] = mapped_column(ARRAY(String(30)))
    purpose: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ConsentReport(Base):
    """The reports a consent covers. Reports are shared one by one, never all at once."""

    __tablename__ = "consent_reports"

    consent_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("consents.id", ondelete="CASCADE"), primary_key=True
    )
    report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("medical_reports.id", ondelete="CASCADE"), primary_key=True
    )


class ConsentRequest(UUIDPrimaryKey, Base):
    __tablename__ = "consent_requests"

    patient_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True
    )
    doctor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("doctor_profiles.id", ondelete="CASCADE"), index=True
    )
    scopes: Mapped[list[str]] = mapped_column(ARRAY(String(30)))
    message: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(10), server_default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AccessLog(Base):
    """Every read of a patient's data by a doctor. Append-only; holds no health values."""

    __tablename__ = "access_logs"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    # No foreign keys: entries must outlive deleted accounts.
    doctor_id: Mapped[uuid.UUID]
    patient_id: Mapped[uuid.UUID] = mapped_column(index=True)
    consent_id: Mapped[uuid.UUID]
    data_category: Mapped[str] = mapped_column(String(30))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
