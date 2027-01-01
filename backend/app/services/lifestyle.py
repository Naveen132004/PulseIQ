"""Water, meals, activity and sleep that the patient logs by hand."""

import uuid
from datetime import UTC, date, datetime, timedelta

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import LifestyleLog
from app.schemas.health import DayTotals, LifestyleDay, LogOut
from app.services import wellness
from app.services.directory import IST

MAX_PER_DAY = 60
MAX_AGE = timedelta(days=30)


def today() -> date:
    return datetime.now(UTC).astimezone(IST).date()


def add(db: Session, patient_id: uuid.UUID, data: BaseModel) -> LifestyleLog:
    now = datetime.now(UTC)
    fields = data.model_dump()
    at: datetime = fields.pop("at") or now
    if at > now + timedelta(minutes=5) or at < now - MAX_AGE:
        raise AppError(422, "invalid_time", "Choose a time in the last 30 days.")
    day = at.astimezone(IST).date()
    if len(_entries(db, patient_id, day)) >= MAX_PER_DAY:
        raise AppError(409, "limit_reached", "This day is full. Delete an entry first.")
    log = LifestyleLog(logged_at=at, local_day=day, **fields)
    log.patient_id = patient_id
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def remove(db: Session, patient_id: uuid.UUID, log_id: uuid.UUID) -> None:
    log = db.scalar(
        select(LifestyleLog).where(LifestyleLog.id == log_id, LifestyleLog.patient_id == patient_id)
    )
    if log is None:
        raise AppError(404, "not_found", "This entry doesn't exist.")
    db.delete(log)
    db.commit()


def _entries(
    db: Session, patient_id: uuid.UUID, first: date, last: date | None = None
) -> list[LifestyleLog]:
    query = select(LifestyleLog).where(
        LifestyleLog.patient_id == patient_id,
        LifestyleLog.local_day.between(first, last or first),
    )
    return list(db.scalars(query.order_by(LifestyleLog.logged_at.desc())))


def _totals(day: date, entries: list[LifestyleLog]) -> DayTotals:
    def total(kind: str) -> float:
        return sum(e.amount or 0 for e in entries if e.kind == kind and e.local_day == day)

    return DayTotals(
        day=day,
        water_ml=total("water"),
        calories=total("meal"),
        meals=sum(1 for e in entries if e.kind == "meal" and e.local_day == day),
        activity_minutes=total("activity"),
        sleep_minutes=total("sleep"),
        protein_g=sum(e.protein_g or 0 for e in entries if e.local_day == day),
        carbs_g=sum(e.carbs_g or 0 for e in entries if e.local_day == day),
        fat_g=sum(e.fat_g or 0 for e in entries if e.local_day == day),
    )


def day(db: Session, patient_id: uuid.UUID, when: date) -> LifestyleDay:
    entries = _entries(db, patient_id, when)
    chosen, known = wellness.settings(db, patient_id), wellness.limits(db, patient_id)
    return LifestyleDay(
        totals=_totals(when, entries),
        water_goal_ml=wellness.water_goal(chosen, known),
        goals=chosen,
        allergy_notes=wellness.allergy_notes([e for e in entries if e.kind == "meal"], known),
        entries=[LogOut.model_validate(entry) for entry in entries],
    )


def week(db: Session, patient_id: uuid.UUID, last: date) -> list[DayTotals]:
    first = last - timedelta(days=6)
    entries = _entries(db, patient_id, first, last)
    return [_totals(first + timedelta(days=offset), entries) for offset in range(7)]
