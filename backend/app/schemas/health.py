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
    SYSTOLIC = "blood_pressure_systolic"
    DIASTOLIC = "blood_pressure_diastolic"
    STEPS = "steps"
    ACTIVE_ENERGY = "active_energy"
    TOTAL_ENERGY = "total_energy"
    EXERCISE = "exercise_minutes"
    SLEEP = "sleep"
    WEIGHT = "weight"


UNITS: dict[str, str] = {
    "heart_rate": "bpm",
    "resting_heart_rate": "bpm",
    "hrv_sdnn": "ms",
    "respiratory_rate": "breaths/min",
    "spo2": "%",
    "blood_pressure_systolic": "mmHg",
    "blood_pressure_diastolic": "mmHg",
    "steps": "steps",
    "active_energy": "kcal",
    "total_energy": "kcal",
    "exercise_minutes": "min",
    "sleep": "min",
    "weight": "kg",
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

    metric: Literal["heart_rate", "resting_heart_rate", "respiratory_rate", "spo2", "weight"]
    value: float
    at: PastDateTime


class DayReadingIn(BaseModel):
    metric: Literal["steps", "sleep"]
    value: float = Field(description="Steps in the whole day, or minutes asleep in the night")
    day: PastDate = Field(description="For sleep, the day the person woke up")


class PressureReadingIn(BaseModel):
    metric: Literal["blood_pressure"]
    systolic: float
    diastolic: float
    at: PastDateTime


ReadingIn = Annotated[
    MomentReadingIn | DayReadingIn | PressureReadingIn, Field(discriminator="metric")
]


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
    protein_g: float | None = Field(None, ge=0, le=500, description="grams, if known")
    carbs_g: float | None = Field(None, ge=0, le=1000, description="grams, if known")
    fat_g: float | None = Field(None, ge=0, le=500, description="grams, if known")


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
    protein_g: float | None
    carbs_g: float | None
    fat_g: float | None


class DayTotals(BaseModel):
    day: date
    water_ml: float
    calories: float
    meals: int
    protein_g: float
    carbs_g: float
    fat_g: float
    activity_minutes: float
    sleep_minutes: float


Diet = Literal["vegetarian", "eggetarian", "vegan", "pescatarian"]
Limited = Literal["fluids", "exercise", "food"]


class WellnessIn(BaseModel):
    """Goals the person sets for themselves. PulseIQ never works one out from health data."""

    calories: int | None = Field(None, ge=1200, le=5000, description="kilocalories a day")
    protein_g: int | None = Field(None, ge=10, le=300)
    carbs_g: int | None = Field(None, ge=20, le=700)
    fat_g: int | None = Field(None, ge=10, le=250)
    water_ml: int | None = Field(None, ge=500, le=5000)
    activity_minutes: int | None = Field(None, ge=5, le=300)
    sleep_minutes: int | None = Field(None, ge=300, le=720)
    diet: Diet | None = None
    limited_by_doctor: list[Limited] = Field(
        default=[], max_length=3, description="PulseIQ makes no suggestion about these"
    )
    suggestions: bool = True


class WellnessOut(WellnessIn):
    model_config = ConfigDict(from_attributes=True)


class Suggestion(BaseModel):
    kind: Literal["water", "activity", "sleep", "food"]
    title: str
    text: str
    because: str = Field(description="The person's own numbers that led to it")


class Suggestions(BaseModel):
    on: bool
    items: list[Suggestion]
    left_out: list[str] = Field(description="What was held back, and why")


class LifestyleDay(BaseModel):
    totals: DayTotals
    water_goal_ml: int | None = Field(
        description="The person's own goal, or a general guide. Null when a doctor limited fluids "
        "and no goal is set"
    )
    goals: WellnessOut
    allergy_notes: list[str] = Field(
        description="Logged meals whose name contains something on the allergy list"
    )
    entries: list[LogOut]
