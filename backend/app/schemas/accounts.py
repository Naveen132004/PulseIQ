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
PRIVACY_VERSION = "2026-12-31"


def _adult(value: date) -> date:
    age = age_on_today(value)
    if age < ADULT_AGE:
        raise ValueError("You must be 18 or older to use PulseIQ")
    if age > 120:
        raise ValueError("Check the year of birth")
    return value


AdultBirthDate = Annotated[date, AfterValidator(_adult)]


NewPassword = Annotated[str, Field(min_length=10, max_length=128)]
EmailedCode = Annotated[str, Field(pattern=r"^[0-9]{6}$")]
Gender = Literal["female", "male", "other", "not_said"]


class Register(BaseModel):
    email: EmailStr
    password: NewPassword
    accept_privacy: Literal[True]


class RegisterPatient(Register):
    full_name: Name
    date_of_birth: AdultBirthDate
    gender: Gender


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
    # The kind of account chosen on the login page. It is checked after the password.
    role: Literal["patient", "doctor", "hospital_admin"] | None = None


class DeleteAccount(BaseModel):
    password: str = Field(min_length=1, max_length=128)


class ForgotPassword(BaseModel):
    email: EmailStr


class ResetPassword(BaseModel):
    email: EmailStr
    code: EmailedCode
    password: NewPassword


class VerifyEmail(BaseModel):
    code: EmailedCode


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
    email_verified: bool
    signup_pending: bool


class SessionOut(BaseModel):
    id: uuid.UUID
    user_agent: str | None
    last_used_at: datetime
    current: bool
