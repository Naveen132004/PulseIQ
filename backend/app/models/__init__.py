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
from app.models.identity import AuditLog, EmailCode, Role, RoleCode, User, UserSession
from app.models.notices import Notification, Reminder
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
from app.models.personal import AssistantConsent, ChatMessage, CycleConsent, CycleLog
from app.models.safety import Alert, SosAcknowledgement, SosEvent

__all__ = [
    "AccessLog",
    "Alert",
    "Allergy",
    "Appointment",
    "AssistantConsent",
    "AuditLog",
    "AvailabilityRule",
    "Base",
    "ChatMessage",
    "Consent",
    "ConsentReport",
    "ConsentRequest",
    "Consultation",
    "CycleConsent",
    "CycleLog",
    "DailySummary",
    "Department",
    "DoctorProfile",
    "EmailCode",
    "EmergencyContact",
    "HealthImport",
    "Hospital",
    "LifestyleLog",
    "Measurement",
    "MedicalCondition",
    "MedicalReport",
    "Medication",
    "Notification",
    "PatientOwned",
    "PatientProfile",
    "Reminder",
    "Role",
    "RoleCode",
    "SosAcknowledgement",
    "SosEvent",
    "Surgery",
    "Symptom",
    "User",
    "UserSession",
]
