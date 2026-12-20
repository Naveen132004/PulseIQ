"""Import every model here so Alembic can see it."""

from app.models.base import Base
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

__all__ = [
    "Allergy",
    "AuditLog",
    "Base",
    "EmergencyContact",
    "MedicalCondition",
    "MedicalReport",
    "Medication",
    "PatientOwned",
    "PatientProfile",
    "Role",
    "RoleCode",
    "Surgery",
    "Symptom",
    "User",
    "UserSession",
]
