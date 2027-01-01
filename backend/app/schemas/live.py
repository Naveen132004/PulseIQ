"""The newest readings, how fresh they are, and where they came from."""

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.health import BaselineOut, Metric, Position

Freshness = Literal["streaming", "recent", "old"]
Source = Literal["watch", "phone", "other", "manual"]


class Where(BaseModel):
    """Who recorded a reading and how it reached PulseIQ."""

    source: Source
    origin: str | None = Field(description="Package name of the app that recorded it")
    device: str | None = Field(description="The patient's name for the connected device")


class LiveReading(BaseModel):
    metric: Metric
    unit: str
    value: float
    measured_at: datetime
    received_at: datetime | None
    freshness: Freshness = Field(
        description="'streaming' only while a connected sensor is sending. Everything else was "
        "synced or entered earlier"
    )
    where: Where
    baseline: BaselineOut | None
    position: Position | None


class DayTotal(BaseModel):
    metric: Metric
    unit: str
    day: date
    is_today: bool
    value: float
    complete: bool
    baseline: BaselineOut | None
    position: Position | None


Stage = Literal["awake", "core", "deep", "rem", "asleep", "in_bed"]


class SleepPart(BaseModel):
    stage: Stage
    start: datetime
    end: datetime


class Night(BaseModel):
    day: date = Field(description="The morning the person woke up")
    start: datetime
    end: datetime
    asleep_minutes: float
    minutes: dict[Stage, float]
    has_stages: bool = Field(description="False when the device only recorded that sleep happened")
    parts: list[SleepPart]
    where: Where


class LiveOut(BaseModel):
    now: datetime
    readings: list[LiveReading]
    totals: list[DayTotal]
    night: Night | None


class HistoryPoint(BaseModel):
    at: datetime
    value: float
    low: float
    high: float
    samples: int


class History(BaseModel):
    metric: Metric
    unit: str
    since: datetime
    until: datetime
    points: list[HistoryPoint]


class MeasurementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    metric: Metric
    unit: str
    value: float
    start_at: datetime
    end_at: datetime
    detail: str | None
    where: Where
