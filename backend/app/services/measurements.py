"""Importing readings, summarising them by day, and comparing each day with the person's usual."""

import uuid
from datetime import UTC, date, datetime, time, timedelta
from typing import IO

from sqlalchemy import delete, func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Alert, DailySummary, HealthImport, Measurement, PatientProfile
from app.schemas.health import (
    UNITS,
    BaselineOut,
    DayPoint,
    DayReadingIn,
    Metric,
    MetricOverview,
    MomentReadingIn,
    Trend,
)
from app.services import alerts, apple_health, audit, baselines
from app.services.directory import IST

MAX_UPLOAD_BYTES = 300 * 1024 * 1024
MIN_HEART_RATE_SAMPLES = 24
BY_HAND = "manual"
SLEEP_MINUTES = (120, 960)  # a night outside this is treated as partly recorded

# Readings are grouped by device first. The phone and the watch both count steps, and adding them
# would count the same steps twice, so the device with the most is used for the day. The same goes
# for sleep. Other metrics are averaged over every reading.
_SUMMARISE = text(
    """
    INSERT INTO daily_summaries (patient_id, metric, day, value, low, high, samples, quality,
                                 by_hand)
    SELECT :patient, metric, local_day,
           CASE WHEN metric IN ('steps', 'sleep') THEN max(total) ELSE sum(total) / sum(n) END,
           min(lowest), max(highest),
           CASE WHEN metric IN ('steps', 'sleep')
                THEN (array_agg(n ORDER BY total DESC))[1] ELSE sum(n) END,
           'ok',
           CASE WHEN metric IN ('steps', 'sleep')
                THEN (array_agg(source ORDER BY total DESC))[1] = 'manual'
                ELSE bool_or(source = 'manual') END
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
# the export was made, which stops part-way through. A total entered by hand is for a whole day.
_MARK_PARTIAL = text(
    """
    UPDATE daily_summaries SET quality = 'partial'
    WHERE patient_id = :patient AND (
        (metric = 'heart_rate' AND samples < :min_heart)
        OR (metric = 'sleep' AND (value < :sleep_low OR value > :sleep_high))
        OR (metric IN ('steps', 'heart_rate') AND day = (
            SELECT max(local_day) FROM measurements
            WHERE patient_id = :patient AND source <> 'manual'))
    )
    """
)


def _count(db: Session, patient_id: uuid.UUID) -> int:
    query = select(func.count()).select_from(Measurement)
    return db.scalar(query.where(Measurement.patient_id == patient_id)) or 0


def rebuild_summaries(db: Session, patient_id: uuid.UUID) -> None:
    # Two rebuilds at once would each try to add the same days.
    db.execute(select(func.pg_advisory_xact_lock(func.hashtext(str(patient_id)))))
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


RANGES = {metric: (low, high) for metric, _, low, high in apple_health.QUANTITIES.values()} | {
    "sleep": (30, 960)
}


def add_reading(
    db: Session, patient: PatientProfile, data: MomentReadingIn | DayReadingIn
) -> Measurement:
    """One reading typed in by the patient. It goes through the same checks as an imported one."""
    low, high = RANGES[data.metric]
    if not low <= data.value <= high:
        message = f"Enter a value from {low:,} to {high:,}."
        raise AppError(422, "out_of_range", message)
    if isinstance(data, MomentReadingIn):
        at = data.at
    else:
        at = datetime.combine(data.day, time(), IST)
        today = datetime.now(IST).date()
        if data.day > today or (data.metric == "steps" and data.day == today):
            message = "Steps are for a whole day, so choose a day that has ended."
            if data.metric == "sleep":
                message = "The day can't be in the future."
            raise AppError(422, "day_not_over", message)
    day = at.astimezone(IST).date()
    if day.year < apple_health.EARLIEST_YEAR:
        raise AppError(422, "too_old", "Choose a date from 2000 onwards.")
    reading: Measurement | None = db.scalar(
        insert(Measurement)
        .values(
            patient_id=patient.id,
            metric=data.metric,
            start_at=at,
            end_at=at,
            local_day=day,
            value=data.value,
            source=BY_HAND,
            detail="asleep" if data.metric == "sleep" else None,
        )
        .on_conflict_do_nothing()
        .returning(Measurement)
    )
    if reading is None:
        message = "You already entered this. Delete the earlier entry to change it."
        raise AppError(409, "duplicate", message)
    audit.record(db, "health.reading_added", patient.user_id, reading.id)
    _refresh(db, patient.id)
    return reading


def readings_by_hand(db: Session, patient_id: uuid.UUID) -> list[Measurement]:
    query = select(Measurement).where(
        Measurement.patient_id == patient_id, Measurement.source == BY_HAND
    )
    return list(db.scalars(query.order_by(Measurement.start_at.desc()).limit(100)))


def delete_reading(db: Session, patient: PatientProfile, reading_id: uuid.UUID) -> None:
    """Only readings entered by hand can be deleted one by one."""
    reading = db.scalar(
        select(Measurement).where(
            Measurement.id == reading_id,
            Measurement.patient_id == patient.id,
            Measurement.source == BY_HAND,
        )
    )
    if reading is None:
        raise AppError(404, "not_found", "This reading doesn't exist.")
    db.delete(reading)
    audit.record(db, "health.reading_deleted", patient.user_id, reading_id)
    db.flush()
    _refresh(db, patient.id)


def _refresh(db: Session, patient_id: uuid.UUID) -> None:
    rebuild_summaries(db, patient_id)
    alerts.evaluate(db, patient_id)
    db.commit()


def imports(db: Session, patient_id: uuid.UUID) -> list[HealthImport]:
    query = select(HealthImport).where(HealthImport.patient_id == patient_id)
    return list(db.scalars(query.order_by(HealthImport.created_at.desc()).limit(50)))


def delete_all(db: Session, patient: PatientProfile) -> None:
    """Removes every reading, imported or entered by hand, with the summaries and import history."""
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
                by_hand=row.by_hand,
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
