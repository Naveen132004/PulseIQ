"""Importing readings, summarising them by day, and comparing each day with the person's usual."""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import IO

from sqlalchemy import delete, func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Alert, DailySummary, HealthImport, Measurement, PatientProfile
from app.schemas.health import UNITS, BaselineOut, DayPoint, Metric, MetricOverview, Trend
from app.services import alerts, apple_health, audit, baselines

MAX_UPLOAD_BYTES = 300 * 1024 * 1024
MIN_HEART_RATE_SAMPLES = 24
SLEEP_MINUTES = (120, 960)  # a night outside this is treated as partly recorded

# Readings are grouped by device first. The phone and the watch both count steps, and adding them
# would count the same steps twice, so the device with the most is used for the day. The same goes
# for sleep. Other metrics are averaged over every reading.
_SUMMARISE = text(
    """
    INSERT INTO daily_summaries (patient_id, metric, day, value, low, high, samples, quality)
    SELECT :patient, metric, local_day,
           CASE WHEN metric IN ('steps', 'sleep') THEN max(total) ELSE sum(total) / sum(n) END,
           min(lowest), max(highest),
           CASE WHEN metric IN ('steps', 'sleep')
                THEN (array_agg(n ORDER BY total DESC))[1] ELSE sum(n) END,
           'ok'
    FROM (
        SELECT metric, local_day, source, sum(value) AS total, count(*) AS n,
               min(value) AS lowest, max(value) AS highest
        FROM measurements
        WHERE patient_id = :patient AND (metric <> 'sleep' OR detail = ANY(:asleep))
        GROUP BY metric, local_day, source
    ) per_device
    GROUP BY metric, local_day
    """
)
# Days that can't be compared fairly: too few heart readings, an implausible night, or the day
# the export was made, which stops part-way through.
_MARK_PARTIAL = text(
    """
    UPDATE daily_summaries SET quality = 'partial'
    WHERE patient_id = :patient AND (
        (metric = 'heart_rate' AND samples < :min_heart)
        OR (metric = 'sleep' AND (value < :sleep_low OR value > :sleep_high))
        OR (metric IN ('steps', 'heart_rate') AND day = (
            SELECT max(local_day) FROM measurements WHERE patient_id = :patient))
    )
    """
)


def _count(db: Session, patient_id: uuid.UUID) -> int:
    query = select(func.count()).select_from(Measurement)
    return db.scalar(query.where(Measurement.patient_id == patient_id)) or 0


def rebuild_summaries(db: Session, patient_id: uuid.UUID) -> None:
    db.execute(delete(DailySummary).where(DailySummary.patient_id == patient_id))
    db.execute(_SUMMARISE, {"patient": patient_id, "asleep": list(apple_health.ASLEEP)})
    db.execute(
        _MARK_PARTIAL,
        {
            "patient": patient_id,
            "min_heart": MIN_HEART_RATE_SAMPLES,
            "sleep_low": SLEEP_MINUTES[0],
            "sleep_high": SLEEP_MINUTES[1],
        },
    )


def import_apple_health(db: Session, patient: PatientProfile, file: IO[bytes]) -> HealthImport:
    """Stores the readings that pass the checks. Importing the same file again adds nothing."""
    reader = apple_health.Reader(datetime.now(UTC))
    before = _count(db, patient.id)
    valid = 0
    add = insert(Measurement).on_conflict_do_nothing(
        index_elements=["patient_id", "metric", "start_at", "end_at", "source"]
    )
    try:
        for batch in reader.read(apple_health.open_export(file)):
            valid += len(batch)
            db.execute(add, [reading | {"patient_id": patient.id} for reading in batch])
    except apple_health.NotAppleHealth as exc:
        db.rollback()
        raise AppError(422, "unreadable_export", str(exc)) from exc
    added = _count(db, patient.id) - before
    if added:
        rebuild_summaries(db, patient.id)
        alerts.evaluate(db, patient.id)
    record = HealthImport(
        source="apple_health_export",
        records_seen=reader.seen,
        added=added,
        duplicates=valid - added,
        unsupported=reader.unsupported,
        rejected=dict(reader.rejected),
        first_at=reader.first_at,
        last_at=reader.last_at,
    )
    record.patient_id = patient.id
    db.add(record)
    db.flush()
    audit.record(db, "health.imported", patient.user_id, record.id)
    db.commit()
    db.refresh(record)
    return record


def imports(db: Session, patient_id: uuid.UUID) -> list[HealthImport]:
    query = select(HealthImport).where(HealthImport.patient_id == patient_id)
    return list(db.scalars(query.order_by(HealthImport.created_at.desc()).limit(50)))


def delete_all(db: Session, patient: PatientProfile) -> None:
    """Removes every imported reading and summary. The import history goes too."""
    for model in (Measurement, DailySummary, HealthImport, Alert):
        db.execute(delete(model).where(model.patient_id == patient.id))
    audit.record(db, "health.deleted", patient.user_id)
    db.commit()


def _days(
    db: Session, patient_id: uuid.UUID, metric: str, since: date | None = None
) -> list[DailySummary]:
    query = select(DailySummary).where(
        DailySummary.patient_id == patient_id, DailySummary.metric == metric
    )
    if since:
        query = query.where(DailySummary.day >= since)
    return list(db.scalars(query.order_by(DailySummary.day)))


def _points(rows: list[DailySummary], shown: int) -> list[DayPoint]:
    """Each day with the usual range worked out from the days before it. Partial days are shown
    but are never used to build a range."""
    history = [(row.day, row.value) for row in rows if row.quality == "ok"]
    points = []
    for row in rows[-shown:]:
        usual = baselines.baseline(history, row.day)
        points.append(
            DayPoint(
                day=row.day,
                value=row.value,
                low=row.low,
                high=row.high,
                samples=row.samples,
                quality=row.quality,
                baseline=BaselineOut.model_validate(usual) if usual else None,
                position=baselines.position(row.value, usual) if row.quality == "ok" else None,
            )
        )
    return points


def trend(db: Session, patient_id: uuid.UUID, metric: Metric, days: int) -> Trend:
    """The last `days` days that have data, counted back from the newest day on record."""
    newest = db.scalar(
        select(func.max(DailySummary.day)).where(
            DailySummary.patient_id == patient_id, DailySummary.metric == metric
        )
    )
    points: list[DayPoint] = []
    if newest:
        first_shown = newest - timedelta(days=days - 1)
        rows = _days(db, patient_id, metric, first_shown - timedelta(days=baselines.WINDOW_DAYS))
        points = _points(rows, sum(1 for row in rows if row.day >= first_shown))
    return Trend(metric=metric, unit=UNITS[metric], points=points)


def overview(db: Session, patient_id: uuid.UUID) -> list[MetricOverview]:
    """One line per metric that has data: its span, its gaps and its newest day."""
    found = []
    for metric in Metric:
        rows = _days(db, patient_id, metric)
        if not rows:
            continue
        first, last = rows[0].day, rows[-1].day
        found.append(
            MetricOverview(
                metric=metric,
                unit=UNITS[metric],
                first_day=first,
                last_day=last,
                days=len(rows),
                missing_days=(last - first).days + 1 - len(rows),
                latest=_points(rows[-(baselines.WINDOW_DAYS + 1) :], 1)[0],
            )
        )
    return found
