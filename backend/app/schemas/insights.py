"""What changed in the patient's data, what it was compared with, and how far to trust it."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.health import Metric

Trust = Literal["good", "limited"]


class Reliability(BaseModel):
    level: Trust
    reasons: list[str] = Field(description="Why it is limited. Empty when it is good")


class Change(BaseModel):
    metric: Metric
    unit: str
    value: float
    median: float
    low: float
    high: float
    direction: Literal["above", "below"]
    days_in_a_row: int | None = Field(description="Only for readings that can raise an alert")
    raises_alerts: bool = Field(
        description="False for a reading that is shown but never raises an alert"
    )
    reliability: Reliability


class Background(BaseModel):
    kind: Literal["medication", "condition", "symptom", "sleep", "activity", "water", "meals"]
    text: str


class WeekChange(BaseModel):
    metric: Metric
    unit: str
    this_week: float = Field(description="Average of the complete days in the last 7")
    earlier: float = Field(description="Average of the complete days in the 28 before that")
    percent: float
    days: int


class Insights(BaseModel):
    day: date | None = Field(description="The newest complete day, or null with no readings")
    level: Literal["notice", "attention", "important"] | None
    summary: str
    changes: list[Change]
    steady: list[Metric] = Field(description="Within the usual range that day")
    learning: list[Metric] = Field(description="Not enough earlier days to have a usual range")
    context: list[str] = Field(description="What was weighed in working out the level")
    background: list[Background] = Field(
        description="Also on record around that day. It doesn't change the level, and PulseIQ "
        "can't tell whether it is connected"
    )
    steps: list[str] = Field(description="How the level was reached, in order")
    week: list[WeekChange]


EventKind = Literal[
    "alert", "symptom", "report", "medication", "condition", "surgery", "appointment", "device",
    "sos",
]  # fmt: skip


class TimelineEvent(BaseModel):
    kind: EventKind
    day: date
    at: datetime | None = Field(description="Null when only the day is known")
    title: str
    detail: str | None


class Timeline(BaseModel):
    events: list[TimelineEvent]
    earlier: date | None = Field(description="Pass as `before` for the next page")


# The intelligence page

BaselineStatus = Literal["none", "learning", "young", "established"]


class MetricStanding(BaseModel):
    """One reading's usual range, and how much of the last four weeks it was built from."""

    metric: Metric
    unit: str
    status: BaselineStatus = Field(
        description="'learning' has too few days for a range. 'young' has a range from fewer "
        "than 14 days, which can't support the highest alert level"
    )
    days_used: int
    days_needed: int
    low: float | None
    median: float | None
    high: float | None
    latest: float
    latest_day: date
    position: Literal["below", "within", "above"] | None
    raises_alerts: bool
    full_days: int = Field(description="Of the 28 days ending on the newest day")
    partial_days: int
    missing_days: int
    days_by_hand: int
    trust: Literal["good", "fair", "low"]


class ModelPart(BaseModel):
    metric: Metric
    distance: float = Field(description="From usual, in robust standard deviations")
    share: float = Field(description="Of the score that this reading accounts for, 0 to 1")


class ModelOpinion(BaseModel):
    """Machine learning on the person's own earlier days. It never raises an alert."""

    status: Literal["learning", "not_enough_that_day", "ready"]
    day: date | None
    days_learned: int
    days_needed: int
    score: float | None = Field(description="0 to 1. Around 0.5 is ordinary. Not a health score")
    needed: float | None = Field(description="From this score the day stands out")
    unusual: bool | None
    parts: list[ModelPart]


class MethodCount(BaseModel):
    method: Literal["fixed_limits", "personal_baseline", "context_aware", "machine_learning"]
    days_judged: int
    days_flagged: int


class PastEvent(BaseModel):
    day: date
    level: Literal["notice", "attention", "important"] | None = Field(
        description="Null when only the machine learning model found the day unusual"
    )
    title: str
    explanation: str
    model_agrees: bool | None = Field(description="Null when the model could not judge the day")


class Intelligence(BaseModel):
    newest_day: date | None
    standings: list[MetricStanding]
    model: ModelOpinion
    methods: list[MethodCount] = Field(
        description="How often each method would have spoken up over the same days. Counts, not "
        "accuracy: nobody knows which of these days really mattered"
    )
    events: list[PastEvent]
    engine_version: str
    model_version: str
