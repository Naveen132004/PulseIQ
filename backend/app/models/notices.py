"""Messages shown inside PulseIQ, and the reminders a patient sets."""

import uuid
from datetime import datetime, time

from sqlalchemy import DateTime, ForeignKey, Index, SmallInteger, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.core.crypto import EncryptedText
from app.models.base import Base, UUIDPrimaryKey
from app.models.patient import PatientOwned


class Notification(UUIDPrimaryKey, Base):
    """Never holds a health value. A message to a doctor never names the patient, so nothing is
    left behind when a patient deletes their account."""

    __tablename__ = "notifications"
    __table_args__ = (
        # The same event is never announced twice. Rows without a key are not compared.
        UniqueConstraint("user_id", "key"),
        Index("ix_notifications_user_created", "user_id", "created_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(20))
    text: Mapped[str] = mapped_column(EncryptedText)
    key: Mapped[str | None] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Reminder(PatientOwned, Base):
    """Repeats every week on the chosen days, in Indian Standard Time. Monday is 0."""

    __tablename__ = "reminders"

    label: Mapped[str] = mapped_column(EncryptedText)
    at_time: Mapped[time]
    days: Mapped[list[int]] = mapped_column(ARRAY(SmallInteger))
    active: Mapped[bool] = mapped_column(default=True, server_default="true")
