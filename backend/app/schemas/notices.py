import uuid
from datetime import datetime, time
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.schemas.common import Name
from app.schemas.patient import ItemOut

Kind = Literal["appointment", "sharing", "alert", "reminder", "account"]


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: Kind
    text: str
    created_at: datetime
    read_at: datetime | None


class Notifications(BaseModel):
    unread: int
    items: list[NotificationOut]


def _whole_minute(value: time) -> time:
    if value.tzinfo or value.second or value.microsecond:
        raise ValueError("Give the time as hours and minutes")
    return value


class ReminderIn(BaseModel):
    label: Name
    at_time: Annotated[time, AfterValidator(_whole_minute)] = Field(
        description="Indian Standard Time"
    )
    days: Annotated[
        list[Annotated[int, Field(ge=0, le=6)]],
        Field(min_length=1, max_length=7, description="Monday is 0"),
        AfterValidator(lambda days: sorted(set(days))),
    ]
    active: bool = True


class ReminderOut(ReminderIn, ItemOut): ...
