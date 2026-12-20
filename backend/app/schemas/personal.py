"""The assistant and the cycle log."""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.common import OptionalText1000

# Assistant


class AssistantConsentIn(BaseModel):
    accept: Literal[True] = Field(description="Questions are sent to an outside AI service")
    use_health_data: bool = Field(description="Let the assistant read your readings and records")


class AssistantConsentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    use_health_data: bool
    accepted_at: datetime


class AskIn(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: Literal["user", "assistant"]
    kind: Literal["question", "answer", "urgent", "refused"]
    content: str
    tools_used: list[str]
    created_at: datetime


class AssistantState(BaseModel):
    configured: bool = Field(description="False when the server has no AI key")
    provider: Literal["anthropic", "google"] | None = Field(
        description="The outside AI service questions are sent to"
    )
    consent: AssistantConsentOut | None
    messages: list[ChatMessageOut]


# Cycle log

Flow = Literal["none", "spotting", "light", "medium", "heavy"]
CycleSymptom = Literal[
    "cramps",
    "headache",
    "back_pain",
    "bloating",
    "tender_breasts",
    "fatigue",
    "mood_changes",
    "acne",
]


class CycleEnableIn(BaseModel):
    accept: Literal[True]


class CycleLogIn(BaseModel):
    flow: Flow
    symptoms: list[CycleSymptom] = Field(default=[], max_length=8)
    notes: OptionalText1000 = None


class CycleLogOut(CycleLogIn):
    day: date


class CycleSummary(BaseModel):
    """Counted from the patient's own logs. Not a prediction."""

    last_period_start: date | None
    cycles_counted: int
    average_cycle_days: int | None
    shortest_cycle_days: int | None
    longest_cycle_days: int | None


class CycleState(BaseModel):
    enabled: bool
    enabled_at: datetime | None
    logs: list[CycleLogOut]
    summary: CycleSummary | None
