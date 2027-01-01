"""Imported readings, trends and lifestyle logs."""

import uuid
from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.common import PastDate, PastDateTime


class Metric(StrEnum):
    HEART_RATE = "heart_rate"
    RESTING_HEART_RATE = "resting_heart_rate"
    HRV = "hrv_sdnn"
    RESPIRATORY_RATE = "respiratory_rate"
    SPO2 = "spo2"
    STEPS = "steps"
    SLEEP = "sleep"


UNITS: dict[str, str] = {
    "heart_rate": "bpm",
    "resting_heart_rate": "bpm",
    "hrv_sdnn": "ms",
    "respiratory_rate": "breaths/min",
    "spo2": "%",
    "steps": "steps",
    "sleep": "min",
}


class ImportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    source: str
    records_seen: int
    added: int
    duplicates: int
    unsupported: int
    rejected: dict[str, int]
    first_at: datetime | None
    last_at: datetime | None


class MomentReadingIn(BaseModel):
    """Heart rate variability is left out: devices work it out in ways that can't be compared."""

    metric: Literal["heart_rate", "resting_heart_rate", "respiratory_rate", "spo2"]
    value: float
    at: PastDateTime


class DayReadingIn(BaseModel):
    metric: Literal["steps", "sleep"]
    value: float = Field(description="Steps in the whole day, or minutes asleep in the night")
    day: PastDate = Field(description="For sleep, the day the person woke up")


ReadingIn = Annotated[MomentReadingIn | DayReadingIn, Field(discriminator="metric")]


class ReadingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    metric: Metric
    value: float
    local_day: date
    start_at: datetime


class BaselineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    median: float
    low: float
    high: float
    days_used: int


Position = Literal["below", "within", "above"]


class DayPoint(BaseModel):
    day: date
    value: float
    low: float
    high: float
    samples: int
    quality: Literal["ok", "partial"]
    by_hand: bool = Field(description="The value includes a reading entered by hand")
    baseline: BaselineOut | None
    position: Position | None


class MetricOverview(BaseModel):
    metric: Metric
    unit: str
    first_day: date
    last_day: date
    days: int
    missing_days: int
    latest: DayPoint


class Trend(BaseModel):
    metric: Metric
    unit: str
    points: list[DayPoint]


# Lifestyle logs. Each kind has its own rules.

_Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class _LogIn(BaseModel):
    at: AwareDatetime | None = Field(None, description="Defaults to now")


class WaterIn(_LogIn):
    kind: Literal["water"]
    amount: float = Field(ge=50, le=2000, description="millilitres")


class MealIn(_LogIn):
    kind: Literal["meal"]
    label: _Label
    detail: Literal["breakfast", "lunch", "dinner", "snack"]
    amount: float | None = Field(None, ge=0, le=5000, description="kilocalories, if known")


class ActivityIn(_LogIn):
    kind: Literal["activity"]
    label: _Label
    detail: Literal["light", "moderate", "vigorous"]
    amount: float = Field(ge=1, le=600, description="minutes")


class SleepIn(_LogIn):
    kind: Literal["sleep"]
    amount: float = Field(ge=30, le=960, description="minutes slept")
    detail: Literal["1", "2", "3", "4", "5"] = Field(description="quality, 1 poor to 5 very good")


LogIn = Annotated[WaterIn | MealIn | ActivityIn | SleepIn, Field(discriminator="kind")]


class LogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: Literal["water", "meal", "activity", "sleep"]
    logged_at: datetime
    amount: float | None
    label: str | None
    detail: str | None


class DayTotals(BaseModel):
    day: date
    water_ml: float
    calories: float
    meals: int
    activity_minutes: float
    sleep_minutes: float


class LifestyleDay(BaseModel):
    totals: DayTotals
    water_goal_ml: int
    entries: list[LogOut]
