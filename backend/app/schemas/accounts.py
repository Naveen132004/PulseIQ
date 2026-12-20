import uuid
from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field

from app.schemas.common import (
    Address,
    Name,
    Phone,
    RegistrationNo,
    ShortName,
    Title,
    age_on_today,
)


class Specialization(StrEnum):
    GENERAL = "General medicine"
    CARDIOLOGY = "Cardiology"
    DERMATOLOGY = "Dermatology"
    ENDOCRINOLOGY = "Endocrinology"
    GYNAECOLOGY = "Gynaecology"
    NEUROLOGY = "Neurology"
    ORTHOPAEDICS = "Orthopaedics"
    PAEDIATRICS = "Paediatrics"
    PSYCHIATRY = "Psychiatry"
    PULMONOLOGY = "Pulmonology"
    OTHER = "Other"


ADULT_AGE = 18
PRIVACY_VERSION = "2026-12"


def _adult(value: date) -> date:
    age = age_on_today(value)
    if age < ADULT_AGE:
        raise ValueError("You must be 18 or older to use PulseIQ")
    if age > 120:
        raise ValueError("Check the year of birth")
    return value


AdultBirthDate = Annotated[date, AfterValidator(_adult)]


class Register(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    accept_privacy: Literal[True]


class RegisterPatient(Register):
    full_name: Name
    date_of_birth: AdultBirthDate


class RegisterDoctor(Register):
    full_name: Name
    specialization: Specialization
    registration_no: RegistrationNo
    council: Name


class RegisterHospital(Register):
    hospital_name: Title
    address: Address
    city: ShortName
    phone: Phone


class Login(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    """The refresh token is never in the body; it is an httpOnly cookie."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105
    expires_in: int


class Me(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    role: str
    is_sample: bool


class SessionOut(BaseModel):
    id: uuid.UUID
    user_agent: str | None
    last_used_at: datetime
    current: bool
