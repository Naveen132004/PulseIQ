"""Patient profile, health background and medical reports."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.crypto import EncryptedText
from app.models.base import Base, Timestamps, UUIDPrimaryKey


class PatientProfile(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "patient_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    full_name: Mapped[str] = mapped_column(String(120))
    date_of_birth: Mapped[date]
    # Seen only by the patient. It decides whether the cycle log is offered.
    gender: Mapped[str | None] = mapped_column(String(20))
    height_cm: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    weight_kg: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    blood_group: Mapped[str | None] = mapped_column(String(3))
    care_preferences: Mapped[str | None] = mapped_column(EncryptedText)
    timezone: Mapped[str] = mapped_column(String(50), server_default="Asia/Kolkata")


class PatientOwned(UUIDPrimaryKey, Timestamps):
    """Base for everything that belongs to exactly one patient."""

    patient_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True
    )


class MedicalCondition(PatientOwned, Base):
    __tablename__ = "medical_conditions"

    name: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(10))
    diagnosed_on: Mapped[date | None]
    notes: Mapped[str | None] = mapped_column(EncryptedText)


class Surgery(PatientOwned, Base):
    __tablename__ = "surgeries"

    name: Mapped[str] = mapped_column(String(120))
    performed_on: Mapped[date | None]
    notes: Mapped[str | None] = mapped_column(EncryptedText)


class Allergy(PatientOwned, Base):
    __tablename__ = "allergies"

    substance: Mapped[str] = mapped_column(String(120))
    severity: Mapped[str] = mapped_column(String(10))
    reaction: Mapped[str | None] = mapped_column(String(200))


class Medication(PatientOwned, Base):
    __tablename__ = "medications"

    name: Mapped[str] = mapped_column(String(120))
    dosage: Mapped[str | None] = mapped_column(String(120))
    start_date: Mapped[date | None]
    end_date: Mapped[date | None]
    notes: Mapped[str | None] = mapped_column(EncryptedText)


class Symptom(PatientOwned, Base):
    __tablename__ = "symptoms"

    name: Mapped[str] = mapped_column(String(120))
    severity: Mapped[int] = mapped_column(Integer)
    onset_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(EncryptedText)


class EmergencyContact(PatientOwned, Base):
    __tablename__ = "emergency_contacts"

    name: Mapped[str] = mapped_column(String(120))
    relationship_label: Mapped[str] = mapped_column(String(60))
    phone: Mapped[str] = mapped_column(EncryptedText)


class MedicalReport(PatientOwned, Base):
    __tablename__ = "medical_reports"

    category: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(150))
    description: Mapped[str | None] = mapped_column(Text)
    report_date: Mapped[date]
    filename: Mapped[str] = mapped_column(String(150))
    mime_type: Mapped[str] = mapped_column(String(40))
    size_bytes: Mapped[int]
    storage_key: Mapped[str] = mapped_column(String(100), unique=True)
