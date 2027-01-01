"""Connected devices and the readings they send. Every unit is fixed by the field's name or note."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints

Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
PairingCode = Annotated[
    str, StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[A-Za-z0-9]{8}$")
]
DataType = Literal[
    "heart_rate",
    "resting_heart_rate",
    "respiratory_rate",
    "spo2",
    "blood_pressure",
    "steps",
    "active_energy",
    "total_energy",
    "sleep",
    "exercise",
    "weight",
]
Trigger = Literal["manual", "background"]


class DeviceIn(BaseModel):
    kind: Literal["health_connect", "bluetooth"]
    label: Label = Field(description="The patient's own name for it, such as My phone")


class DeviceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: Literal["health_connect", "bluetooth"]
    label: str
    status: Literal["waiting", "connected", "disconnected"]
    permissions: list[DataType]
    background: bool = Field(description="The phone may sync while its app is closed")
    created_at: datetime
    connected_at: datetime | None
    disconnected_at: datetime | None
    last_sync_at: datetime | None
    last_error: str | None
    code_expires_at: datetime | None


class NewDevice(BaseModel):
    device: DeviceOut
    code: str | None = Field(description="Shown once. Typed into the phone app to connect it")


class SyncOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    trigger: Literal["manual", "background", "stream"]
    error: str | None
    received: int
    added: int
    updated: int
    duplicates: int
    removed: int
    rejected: dict[str, int]
    origins: list[str]
    first_at: datetime | None
    last_at: datetime | None


# What the phone sends. Times carry the UTC offset where the reading was taken.

Hardware = Literal["watch", "phone", "other"]


class _Record(BaseModel):
    id: Annotated[str, StringConstraints(min_length=1, max_length=80)]
    app: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9._-]{1,100}$")] = Field(
        description="Package name of the app that recorded it"
    )
    hardware: Hardware = "other"


class Sample(BaseModel):
    at: AwareDatetime
    value: float


class HeartRateRecord(_Record):
    type: Literal["heart_rate"]
    samples: list[Sample] = Field(min_length=1, max_length=10_000, description="beats per minute")


class MomentRecord(_Record):
    type: Literal["resting_heart_rate", "respiratory_rate", "spo2", "weight"]
    at: AwareDatetime
    value: float = Field(description="beats or breaths per minute, percent, or kilograms")


class PressureRecord(_Record):
    type: Literal["blood_pressure"]
    at: AwareDatetime
    systolic: float = Field(description="mmHg")
    diastolic: float = Field(description="mmHg")


class TotalRecord(_Record):
    type: Literal["steps", "active_energy", "total_energy"]
    start: AwareDatetime
    end: AwareDatetime
    value: float = Field(description="steps, or kilocalories")


class ExerciseRecord(_Record):
    type: Literal["exercise"]
    start: AwareDatetime
    end: AwareDatetime


class SleepStage(BaseModel):
    start: AwareDatetime
    end: AwareDatetime
    stage: Literal["awake", "light", "deep", "rem", "asleep", "in_bed"]


class SleepRecord(_Record):
    type: Literal["sleep"]
    start: AwareDatetime
    end: AwareDatetime
    stages: list[SleepStage] = Field(default=[], max_length=500)


Record = Annotated[
    HeartRateRecord | MomentRecord | PressureRecord | TotalRecord | ExerciseRecord | SleepRecord,
    Field(discriminator="type"),
]


class SyncIn(BaseModel):
    trigger: Trigger
    records: list[Record] = Field(max_length=1000)
    removed: list[Annotated[str, StringConstraints(min_length=1, max_length=80)]] = Field(
        default=[], max_length=1000, description="Record IDs that no longer exist on the phone"
    )


class SyncFailedIn(BaseModel):
    trigger: Trigger
    error: Literal["permission_missing", "health_connect_unavailable", "read_failed"]


class PairIn(BaseModel):
    code: PairingCode


class PairedOut(BaseModel):
    token: str = Field(description="Kept in the phone's encrypted storage. Shown once")
    label: str


class PhoneStateIn(BaseModel):
    permissions: list[DataType] = Field(max_length=20)
    background: bool


class StreamIn(BaseModel):
    """Heart rate from a Bluetooth sensor, sent by the web page while it is open."""

    samples: list[Sample] = Field(min_length=1, max_length=120)
