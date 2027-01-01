"""One day explained, and everything dated in the patient's own record."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.policy.access import CurrentPatient, Db
from app.schemas.insights import EventKind, Insights, Intelligence, Timeline
from app.services import insights, intelligence, timeline

router = APIRouter(prefix="/patient", tags=["insights"])


@router.get("/insights")
def day_explained(patient: CurrentPatient, db: Db, day: date | None = None) -> Insights:
    """What changed, which readings show it, and how reliable they are. Not a diagnosis."""
    return insights.for_day(db, patient.id, day)


@router.get("/intelligence")
def whole_picture(patient: CurrentPatient, db: Db) -> Intelligence:
    """Usual ranges, how complete the data is, the machine learning opinion, and past events."""
    return intelligence.for_patient(db, patient.id)


@router.get("/timeline")
def whole_record(
    patient: CurrentPatient,
    db: Db,
    before: date | None = None,
    kind: Annotated[list[EventKind] | None, Query()] = None,
    count: Annotated[int, Query(ge=1, le=100)] = 30,
) -> Timeline:
    """Newest first. The cycle log is kept apart and never appears here."""
    return timeline.page(db, patient.id, before, set(kind or ()), count)
