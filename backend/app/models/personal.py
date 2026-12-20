"""The assistant's conversation and the optional cycle log. Both are the patient's alone:
no doctor, hospital or administrator endpoint reads these tables."""

import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.crypto import EncryptedText
from app.models.base import Base
from app.models.patient import PatientOwned


class _OnePerPatient:
    patient_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("patient_profiles.id", ondelete="CASCADE"), primary_key=True
    )
    accepted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class AssistantConsent(_OnePerPatient, Base):
    """The patient agreed that their questions are sent to an outside AI service."""

    __tablename__ = "assistant_consents"

    use_health_data: Mapped[bool] = mapped_column(Boolean)
    # The AI service named in the notice the patient agreed to. A different one needs new consent.
    provider: Mapped[str | None] = mapped_column(String(20))


class ChatMessage(PatientOwned, Base):
    __tablename__ = "chat_messages"

    role: Mapped[str] = mapped_column(String(10))  # user, assistant
    kind: Mapped[str] = mapped_column(String(10))  # question, answer, urgent, refused
    content: Mapped[str] = mapped_column(EncryptedText)
    tools_used: Mapped[list[str]] = mapped_column(JSONB, default=list)


class CycleConsent(_OnePerPatient, Base):
    """The cycle log is off until the patient turns it on. This row is that choice."""

    __tablename__ = "cycle_consents"


class CycleLog(PatientOwned, Base):
    __tablename__ = "cycle_logs"
    __table_args__ = (UniqueConstraint("patient_id", "day"),)

    day: Mapped[date] = mapped_column(Date)
    # JSON with flow, symptoms and notes. Encrypted as a whole, so the database shows only that
    # something was logged on a day.
    detail: Mapped[str] = mapped_column(EncryptedText)
