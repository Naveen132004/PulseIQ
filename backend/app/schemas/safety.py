"""Alerts and SOS."""

import uuid
from datetime import date, datetime
from typing import Annotated, Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    day: date
    level: Literal["notice", "attention", "important"]
    title: str
    message: str
    evidence: dict[str, Any]
    engine_version: str
    acknowledged_at: datetime | None
    feedback: Literal["expected", "unexpected"] | None


class AcknowledgeIn(BaseModel):
    feedback: Literal["expected", "unexpected"] | None = Field(
        None, description="Whether you already knew why this happened"
    )


class SosIn(BaseModel):
    client_event_id: uuid.UUID = Field(description="Made by the app, so a retry can't start two")
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)

    @model_validator(mode="after")
    def both_or_neither(self) -> Self:
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Send both latitude and longitude, or neither.")
        return self


class Helper(BaseModel):
    name: str
    at: datetime


class SosOut(BaseModel):
    id: uuid.UUID
    status: Literal["active", "cancelled", "resolved"]
    started_at: datetime
    ended_at: datetime | None
    has_location: bool
    token: str
    acknowledged_by: list[Helper]


class SosPublic(BaseModel):
    """What someone holding the link sees. No health information."""

    patient_name: str
    status: Literal["active", "cancelled", "resolved"]
    started_at: datetime
    ended_at: datetime | None
    latitude: float | None
    longitude: float | None
    acknowledged_by: list[Helper]


class HelperIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
