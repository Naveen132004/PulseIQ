"""The single gate between a doctor and a patient's health data."""

import uuid

from sqlalchemy.orm import Session

from app.models import Consent, DoctorProfile
from app.schemas.care import Scope
from app.services import consents


def authorize(db: Session, doctor: DoctorProfile, patient_id: uuid.UUID, scope: Scope) -> Consent:
    """Requires a live consent for exactly this category, and records the access first.

    An appointment alone is never enough. Call this before reading anything.
    """
    consent = consents.active_consent(db, doctor.id, patient_id, scope)
    if consent is None:
        raise consents.NOT_SHARED
    consents.log_access(db, consent, scope)
    return consent
