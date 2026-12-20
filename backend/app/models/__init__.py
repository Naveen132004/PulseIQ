"""Import every model here so Alembic can see it."""

from app.models.base import Base
from app.models.care import (
    AccessLog,
    Appointment,
    AvailabilityRule,
    Consent,
    ConsentReport,
    ConsentRequest,
    Consultation,
    Department,
    DoctorProfile,
    Hospital,
)
from app.models.health import DailySummary, HealthImport, LifestyleLog, Measurement
from app.models.identity import AuditLog, Role, RoleCode, User, UserSession
from app.models.patient import (
    Allergy,
    EmergencyContact,
    MedicalCondition,
    MedicalReport,
    Medication,
    PatientOwned,
    PatientProfile,
    Surgery,
    Symptom,
)
from app.models.safety import Alert, SosAcknowledgement, SosEvent

__all__ = [
    "AccessLog",
    "Alert",
    "Allergy",
    "Appointment",
    "AuditLog",
    "AvailabilityRule",
    "Base",
    "Consent",
    "ConsentReport",
    "ConsentRequest",
    "Consultation",
    "DailySummary",
    "Department",
    "DoctorProfile",
    "EmergencyContact",
    "HealthImport",
    "Hospital",
    "LifestyleLog",
    "Measurement",
    "MedicalCondition",
    "MedicalReport",
    "Medication",
    "PatientOwned",
    "PatientProfile",
    "Role",
    "RoleCode",
    "SosAcknowledgement",
    "SosEvent",
    "Surgery",
    "Symptom",
    "User",
    "UserSession",
]
