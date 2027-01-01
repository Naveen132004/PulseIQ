"""The optional cycle log.

Offered to patients whose gender is Female, and off until they turn it on. Never shared: there is
no consent scope for it, the assistant has no tool that reads it, and the SOS page does not show
it. Turning it off deletes every entry.
"""

import itertools
import json
import uuid
from datetime import date, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import CycleConsent, CycleLog, PatientProfile
from app.schemas.personal import CycleLogIn, CycleLogOut, CycleState, CycleSummary
from app.services import audit, lifestyle

BLEEDING = {"light", "medium", "heavy"}
GAP_DAYS = 5  # bleeding after this many clear days starts a new period
PLAUSIBLE = range(15, 91)  # longer or shorter gaps usually mean days were not logged
MAX_CYCLES = 6
OLDEST = timedelta(days=366 * 2)
NOT_OFFERED = AppError(
    403, "not_offered", "The cycle log is offered when your gender is Female in Health profile."
)
NOT_ENABLED = AppError(403, "not_enabled", "Turn the cycle log on first.")


def _out(row: CycleLog) -> CycleLogOut:
    return CycleLogOut(day=row.day, **json.loads(row.detail))


def summary(logs: list[CycleLogOut]) -> CycleSummary:
    """Counts cycles between logged period starts. Describes the past; predicts nothing."""
    days = sorted(log.day for log in logs if log.flow in BLEEDING)
    starts = [
        day
        for index, day in enumerate(days)
        if index == 0 or (day - days[index - 1]).days > GAP_DAYS
    ]
    lengths = [(later - earlier).days for earlier, later in itertools.pairwise(starts)]
    lengths = [length for length in lengths if length in PLAUSIBLE][-MAX_CYCLES:]
    return CycleSummary(
        last_period_start=starts[-1] if starts else None,
        cycles_counted=len(lengths),
        average_cycle_days=round(sum(lengths) / len(lengths)) if len(lengths) >= 2 else None,
        shortest_cycle_days=min(lengths) if len(lengths) >= 2 else None,
        longest_cycle_days=max(lengths) if len(lengths) >= 2 else None,
    )


def state(db: Session, patient_id: uuid.UUID) -> CycleState:
    consent = db.get(CycleConsent, patient_id)
    if consent is None:
        return CycleState(enabled=False, enabled_at=None, logs=[], summary=None)
    query = select(CycleLog).where(CycleLog.patient_id == patient_id).order_by(CycleLog.day.desc())
    logs = [_out(row) for row in db.scalars(query)]
    return CycleState(
        enabled=True, enabled_at=consent.accepted_at, logs=logs, summary=summary(logs)
    )


def enable(db: Session, patient: PatientProfile) -> CycleState:
    if db.get(CycleConsent, patient.id) is None:
        if patient.gender != "female":
            raise NOT_OFFERED
        db.add(CycleConsent(patient_id=patient.id))
        audit.record(db, "cycle.enabled", patient.user_id)
        db.commit()
    return state(db, patient.id)


def disable(db: Session, patient: PatientProfile) -> None:
    db.execute(delete(CycleLog).where(CycleLog.patient_id == patient.id))
    db.execute(delete(CycleConsent).where(CycleConsent.patient_id == patient.id))
    audit.record(db, "cycle.disabled_and_deleted", patient.user_id)
    db.commit()


def _row(db: Session, patient_id: uuid.UUID, day: date) -> CycleLog | None:
    if db.get(CycleConsent, patient_id) is None:
        raise NOT_ENABLED
    return db.scalar(select(CycleLog).where(CycleLog.patient_id == patient_id, CycleLog.day == day))


def save(db: Session, patient: PatientProfile, day: date, data: CycleLogIn) -> CycleState:
    row = _row(db, patient.id, day)
    today = lifestyle.today()
    if day > today or day < today - OLDEST:
        raise AppError(422, "bad_day", "Choose a day in the last two years, not in the future.")
    if row is None:
        row = CycleLog(day=day)
        row.patient_id = patient.id
        db.add(row)
    row.detail = json.dumps(data.model_dump() | {"symptoms": sorted(set(data.symptoms))})
    db.commit()
    return state(db, patient.id)


def remove(db: Session, patient: PatientProfile, day: date) -> None:
    row = _row(db, patient.id, day)
    if row is None:
        raise AppError(404, "not_found", "Nothing is logged for this day.")
    db.delete(row)
    db.commit()
