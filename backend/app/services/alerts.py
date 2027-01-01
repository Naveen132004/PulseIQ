"""Runs the monitoring engine over a patient's daily summaries and keeps the resulting alerts.

Alerts inform the patient. Nothing here contacts anyone or starts an SOS.
"""

import uuid
from dataclasses import asdict
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.intelligence import engine, explain
from app.models import Alert, DailySummary, LifestyleLog, Symptom
from app.services import baselines, notices
from app.services.directory import IST

LOOK_BACK_DAYS = 30
# A day is judged with the range before it, and so is each earlier day of a streak.
DAYS_BEFORE = baselines.WINDOW_DAYS + engine.MAX_STREAK
MIN_VIGOROUS_MINUTES = 20
MIN_SYMPTOM_SEVERITY = 3


Series = dict[str, dict[date, engine.Day]]


def series_since(db: Session, patient_id: uuid.UUID, first: date) -> Series:
    series: Series = {}
    query = select(
        DailySummary.metric, DailySummary.day, DailySummary.value, DailySummary.quality
    ).where(DailySummary.patient_id == patient_id, DailySummary.day >= first)
    for metric, day, value, quality in db.execute(query):
        series.setdefault(metric, {})[day] = engine.Day(value, quality == "ok")
    return series


def newest_day(db: Session, patient_id: uuid.UUID) -> date | None:
    """The newest day with a reading that the engine can judge."""
    query = select(func.max(DailySummary.day)).where(
        DailySummary.patient_id == patient_id, DailySummary.metric.in_(engine.CONCERN)
    )
    return db.scalar(query)


def _evidence(result: engine.Assessment) -> dict[str, object]:
    signals = [asdict(signal) | {"day": signal.day.isoformat()} for signal in result.signals]
    return {"signals": signals, "context": list(result.context), "steps": list(result.steps)}


def everyday(db: Session, patient_id: uuid.UUID) -> tuple[set[date], set[date]]:
    """Days with vigorous activity, and days on which marked symptoms began."""
    vigorous = set(
        db.scalars(
            select(LifestyleLog.local_day).where(
                LifestyleLog.patient_id == patient_id,
                LifestyleLog.kind == "activity",
                LifestyleLog.detail == "vigorous",
                LifestyleLog.amount >= MIN_VIGOROUS_MINUTES,
            )
        )
    )
    symptoms = {
        onset.astimezone(IST).date()
        for onset in db.scalars(
            select(Symptom.onset_at).where(
                Symptom.patient_id == patient_id, Symptom.severity >= MIN_SYMPTOM_SEVERITY
            )
        )
    }
    return vigorous, symptoms


def assess_day(db: Session, patient_id: uuid.UUID, series: Series, day: date) -> engine.Assessment:
    """The same check an alert is made from, for any one day. Stores nothing."""
    vigorous, symptoms = everyday(db, patient_id)
    return engine.assess(series, day, vigorous_days=vigorous, symptom_days=symptoms)


def evaluate(db: Session, patient_id: uuid.UUID) -> None:
    """Brings the alerts for the newest 30 days of data up to date. Does not commit.

    Running it again changes nothing. An alert the patient has acknowledged is left as it is.
    """
    newest = newest_day(db, patient_id)
    if newest is None:
        db.execute(delete(Alert).where(Alert.patient_id == patient_id))
        return
    # Deleting a reading can leave alerts for days that no longer have any data.
    db.execute(delete(Alert).where(Alert.patient_id == patient_id, Alert.day > newest))
    first = newest - timedelta(days=LOOK_BACK_DAYS - 1)
    series = series_since(db, patient_id, first - timedelta(days=DAYS_BEFORE))
    vigorous, symptoms = everyday(db, patient_id)
    existing = {
        alert.day: alert
        for alert in db.scalars(
            select(Alert).where(Alert.patient_id == patient_id, Alert.day >= first)
        )
    }
    new = False
    for offset in range(LOOK_BACK_DAYS):
        day = first + timedelta(days=offset)
        result = engine.assess(series, day, vigorous_days=vigorous, symptom_days=symptoms)
        alert = existing.get(day)
        if alert and alert.acknowledged_at:
            continue
        if result.level is None:
            if alert:
                db.delete(alert)
            continue
        if alert is None:
            alert = Alert(day=day)
            alert.patient_id = patient_id
            db.add(alert)
            new = True
        alert.level = result.level
        alert.title = explain.title(result)
        alert.message = explain.message(result)
        alert.evidence = _evidence(result)
        alert.engine_version = engine.VERSION
    if new:  # one message, however many days an import brought
        message = (
            "PulseIQ found something unusual in your readings. See Health Alerts for the details."
        )
        notices.tell_patient(db, patient_id, "alert", message)


def for_patient(db: Session, patient_id: uuid.UUID) -> list[Alert]:
    query = select(Alert).where(Alert.patient_id == patient_id)
    return list(db.scalars(query.order_by(Alert.day.desc()).limit(100)))


def acknowledge(
    db: Session, patient_id: uuid.UUID, alert_id: uuid.UUID, feedback: str | None
) -> Alert:
    alert = db.scalar(select(Alert).where(Alert.id == alert_id, Alert.patient_id == patient_id))
    if alert is None:
        raise AppError(404, "not_found", "This alert doesn't exist.")
    alert.acknowledged_at = alert.acknowledged_at or datetime.now(UTC)
    alert.feedback = feedback or alert.feedback
    db.commit()
    db.refresh(alert)
    return alert
