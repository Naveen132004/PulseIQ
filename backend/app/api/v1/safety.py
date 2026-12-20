"""Alerts, SOS, and the page a helper opens from an SOS link."""

import uuid
from typing import Literal

from fastapi import APIRouter

from app.core.rate_limit import limit
from app.policy.access import CurrentPatient, Db
from app.schemas import safety
from app.services import alerts, sos

router = APIRouter(tags=["alerts and SOS"])


@router.get("/patient/alerts")
def list_alerts(patient: CurrentPatient, db: Db) -> list[safety.AlertOut]:
    """Each alert carries the readings, ranges and context it was built from."""
    return [safety.AlertOut.model_validate(a) for a in alerts.for_patient(db, patient.id)]


@router.post("/patient/alerts/{alert_id}/acknowledge")
def acknowledge_alert(
    alert_id: uuid.UUID, data: safety.AcknowledgeIn, patient: CurrentPatient, db: Db
) -> safety.AlertOut:
    alert = alerts.acknowledge(db, patient.id, alert_id, data.feedback)
    return safety.AlertOut.model_validate(alert)


@router.post("/patient/sos", status_code=201)
def start_sos(data: safety.SosIn, patient: CurrentPatient, db: Db) -> safety.SosOut:
    """Only the patient can start an SOS. PulseIQ does not contact anyone by itself."""
    limit("sos", str(patient.id), 10, 3600)
    return sos.start(db, patient, data)


@router.get("/patient/sos")
def list_sos(patient: CurrentPatient, db: Db) -> list[safety.SosOut]:
    return sos.history(db, patient.id)


@router.post("/patient/sos/{event_id}/{action}")
def end_sos(
    event_id: uuid.UUID, action: Literal["cancel", "resolve"], patient: CurrentPatient, db: Db
) -> safety.SosOut:
    status = "cancelled" if action == "cancel" else "resolved"
    return sos.end(db, patient, event_id, status)


@router.get("/public/sos/{token}")
def view_sos(token: str, db: Db) -> safety.SosPublic:
    """For the person the patient sent the link to. Needs no account and shows no health data."""
    limit("sos-view", token, 60)
    return sos.public_view(db, token)


@router.post("/public/sos/{token}/acknowledge")
def acknowledge_sos(token: str, data: safety.HelperIn, db: Db) -> safety.SosPublic:
    limit("sos-answer", token, 10)
    return sos.acknowledge(db, token, data.name)
