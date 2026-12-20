import uuid
from datetime import date, datetime, time
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from app.schemas.accounts import Specialization
from app.schemas.common import (
    Address,
    LongText,
    Name,
    OptionalText200,
    OptionalText1000,
    OptionalText2000,
    Phone,
    RegistrationNo,
    ShortName,
    Title,
)
from app.schemas.patient import (
    AllergyOut,
    ConditionOut,
    MedicationOut,
    SurgeryOut,
)

ReviewStatus = Literal["pending", "verified", "rejected"]
HospitalStatus = Literal["pending", "approved", "rejected"]
AppointmentStatus = Literal["requested", "accepted", "rejected", "cancelled", "completed"]


class Scope(StrEnum):
    """What a patient can share with a doctor. Each is granted and checked separately."""

    PROFILE = "profile_basic"
    HISTORY = "conditions_history"
    MEDICATIONS = "allergies_medications"
    SYMPTOMS = "symptoms"
    REPORTS = "reports_selected"
    MEASUREMENTS = "measurements"


Scopes = Annotated[list[Scope], Field(min_length=1, max_length=len(Scope))]


class FromRow(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Decision(BaseModel):
    approve: bool


# Directory


class HospitalPublic(FromRow):
    id: uuid.UUID
    name: str
    address: str
    city: str


class DoctorPublic(BaseModel):
    id: uuid.UUID
    full_name: str
    specialization: str
    qualifications: str | None
    years_experience: int | None
    bio: str | None
    hospital_name: str | None
    department_name: str | None
    city: str | None


# Doctor


class DoctorProfileIn(BaseModel):
    full_name: Name
    specialization: Specialization
    qualifications: OptionalText200 = None
    years_experience: Annotated[int, Field(ge=0, le=70)] | None = None
    bio: OptionalText1000 = None
    registration_no: RegistrationNo
    council: Name
    hospital_id: uuid.UUID | None = None


class DoctorProfileOut(DoctorProfileIn, FromRow):
    id: uuid.UUID
    department_id: uuid.UUID | None
    verification_status: ReviewStatus
    is_active: bool


class AvailabilityRuleIO(FromRow):
    weekday: int = Field(ge=0, le=6, description="Monday is 0")
    start_time: time
    end_time: time

    @model_validator(mode="after")
    def half_hours_in_order(self) -> Self:
        for value in (self.start_time, self.end_time):
            if value.minute not in (0, 30) or value.second or value.tzinfo:
                raise ValueError("Times must be on the hour or half hour")
        if self.start_time >= self.end_time:
            raise ValueError("The end time must be after the start time")
        return self


class AvailabilityIn(BaseModel):
    rules: list[AvailabilityRuleIO] = Field(max_length=21)


# Hospital


class HospitalIn(BaseModel):
    name: Title
    address: Address
    city: ShortName
    phone: Phone


class HospitalOut(HospitalIn, FromRow):
    id: uuid.UUID
    status: HospitalStatus


class DepartmentIn(BaseModel):
    name: ShortName


class DepartmentOut(DepartmentIn, FromRow):
    id: uuid.UUID


class HospitalDoctorOut(FromRow):
    id: uuid.UUID
    full_name: str
    specialization: str
    registration_no: str
    council: str
    department_id: uuid.UUID | None
    verification_status: ReviewStatus
    is_active: bool


class HospitalDoctorUpdate(BaseModel):
    department_id: uuid.UUID | None
    is_active: bool


class PendingDoctorOut(HospitalDoctorOut):
    hospital_name: str | None = None


class HospitalAppointment(BaseModel):
    """No patient and no reason: administrators see scheduling facts only."""

    id: uuid.UUID
    starts_at: datetime
    status: AppointmentStatus
    doctor_name: str


class HospitalSummary(BaseModel):
    doctors: int
    verified_doctors: int
    departments: int
    appointments: dict[str, int]


# Appointments


class AppointmentIn(BaseModel):
    doctor_id: uuid.UUID
    starts_at: AwareDatetime
    reason: OptionalText1000 = None


class RescheduleIn(BaseModel):
    starts_at: AwareDatetime


class AppointmentOut(BaseModel):
    id: uuid.UUID
    starts_at: datetime
    status: AppointmentStatus
    reason: str | None
    has_consultation: bool


class PatientAppointment(AppointmentOut):
    doctor_id: uuid.UUID
    doctor_name: str
    specialization: str
    hospital_name: str | None


class DoctorAppointment(AppointmentOut):
    patient_id: uuid.UUID
    patient_name: str


class ConsultationIn(BaseModel):
    notes: LongText
    recommendations: OptionalText2000 = None
    prescription: OptionalText2000 = None
    follow_up_on: date | None = None


class ConsultationOut(ConsultationIn, FromRow):
    updated_at: datetime


# Consent


class ConsentIn(BaseModel):
    doctor_id: uuid.UUID
    scopes: Scopes
    report_ids: list[uuid.UUID] = Field(default_factory=list, max_length=100)
    purpose: OptionalText200 = None
    days: int = Field(30, ge=1, le=365)

    @model_validator(mode="after")
    def reports_match_scope(self) -> Self:
        if (Scope.REPORTS in self.scopes) != bool(self.report_ids):
            raise ValueError("Choose which reports to share, or untick reports")
        return self


class ConsentOut(BaseModel):
    id: uuid.UUID
    doctor_id: uuid.UUID
    doctor_name: str
    specialization: str
    scopes: list[Scope]
    report_ids: list[uuid.UUID]
    purpose: str | None
    created_at: datetime
    expires_at: datetime
    revoked_at: datetime | None
    active: bool


class ConsentRequestIn(BaseModel):
    scopes: Scopes
    message: OptionalText200 = None


class ConsentRequestOut(BaseModel):
    id: uuid.UUID
    doctor_id: uuid.UUID
    doctor_name: str
    specialization: str
    scopes: list[Scope]
    message: str | None
    created_at: datetime


class AccessLogOut(BaseModel):
    doctor_name: str
    data_category: str
    at: datetime


class PatientAccess(BaseModel):
    """What one doctor may currently see of one patient."""

    patient_id: uuid.UUID
    full_name: str
    scopes: list[Scope]
    expires_at: datetime | None
    pending_request: bool


class HistoryOut(BaseModel):
    conditions: list[ConditionOut]
    surgeries: list[SurgeryOut]


class MedicationsOut(BaseModel):
    allergies: list[AllergyOut]
    medications: list[MedicationOut]
