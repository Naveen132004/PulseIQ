import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.schemas.accounts import AdultBirthDate, Gender
from app.schemas.common import (
    Name,
    OptionalText120,
    OptionalText200,
    OptionalText1000,
    OptionalText2000,
    PastDate,
    PastDateTime,
    Title,
)

BloodGroup = Literal["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]


class ProfileIn(BaseModel):
    full_name: Name
    date_of_birth: AdultBirthDate
    gender: Gender | None = None
    height_cm: Annotated[Decimal, Field(ge=50, le=260, decimal_places=1)] | None = None
    weight_kg: Annotated[Decimal, Field(ge=20, le=400, decimal_places=1)] | None = None
    blood_group: BloodGroup | None = None
    care_preferences: OptionalText2000 = None


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    date_of_birth: date
    age: int
    height_cm: float | None
    weight_kg: float | None
    blood_group: BloodGroup | None
    care_preferences: str | None


class MyProfile(ProfileOut):
    """What the patient sees. Doctors get `ProfileOut`, which leaves gender out."""

    gender: Gender | None
    cycle_available: bool


class ItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime


class ConditionIn(BaseModel):
    name: Name
    status: Literal["active", "resolved"] = "active"
    diagnosed_on: PastDate | None = None
    notes: OptionalText2000 = None


class ConditionOut(ConditionIn, ItemOut): ...


class SurgeryIn(BaseModel):
    name: Name
    performed_on: PastDate | None = None
    notes: OptionalText2000 = None


class SurgeryOut(SurgeryIn, ItemOut): ...


class AllergyIn(BaseModel):
    substance: Name
    severity: Literal["mild", "moderate", "severe", "unknown"] = "unknown"
    reaction: OptionalText200 = None


class AllergyOut(AllergyIn, ItemOut): ...


class MedicationIn(BaseModel):
    name: Name
    dosage: OptionalText120 = None
    start_date: PastDate | None = None
    end_date: date | None = None
    notes: OptionalText2000 = None

    @model_validator(mode="after")
    def dates_in_order(self) -> Self:
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("The end date must be after the start date")
        return self


class MedicationOut(MedicationIn, ItemOut): ...


class SymptomIn(BaseModel):
    name: Name
    severity: int = Field(ge=1, le=5)
    onset_at: PastDateTime
    notes: OptionalText2000 = None


class SymptomOut(SymptomIn, ItemOut): ...


class ContactIn(BaseModel):
    name: Name
    relationship_label: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)
    ]
    phone: Annotated[str, StringConstraints(pattern=r"^\+?[0-9][0-9 -]{6,17}$")]


class ContactOut(ContactIn, ItemOut): ...


class ReportCategory(StrEnum):
    LAB = "lab"
    PRESCRIPTION = "prescription"
    IMAGING = "imaging"
    DISCHARGE = "discharge"
    OTHER = "other"


class ReportIn(BaseModel):
    title: Title
    category: ReportCategory
    report_date: PastDate
    description: OptionalText1000 = None


class ReportOut(ReportIn, ItemOut):
    filename: str
    mime_type: str
    size_bytes: int


class ReportPage(BaseModel):
    items: list[ReportOut]
    next_cursor: str | None
