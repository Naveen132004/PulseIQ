"""Importing readings, summarising them by day, and comparing each day with the person's usual."""

import uuid
from collections.abc import Iterable
from datetime import UTC, date, datetime, time, timedelta
from typing import IO

from sqlalchemy import delete, func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import (
    Alert,
    DailySummary,
    HealthImport,
    Measurement,
    PatientProfile,
    SyncRun,
)
from app.schemas.health import (
    UNITS,
    BaselineOut,
    DayPoint,
    DayReadingIn,
    Metric,
    MetricOverview,
    MomentReadingIn,
    PressureReadingIn,
    Trend,
)
from app.services import alerts, apple_health, audit, baselines
from app.services.directory import IST
from app.services.reading_rules import ASLEEP, EARLIEST_YEAR, LIMITS, pressure_problem

MAX_UPLOAD_BYTES = 300 * 1024 * 1024
MIN_HEART_RATE_SAMPLES = 24
BY_HAND = "manual"
PRESSURES = ("blood_pressure_systolic", "blood_pressure_diastolic")
HandReading = MomentReadingIn | DayReadingIn | PressureReadingIn
SLEEP_MINUTES = (120, 960)  # a night outside this is treated as partly recorded

# Whole-day totals. Readings are grouped by device and app first: the phone and the watch both count
# steps, and adding them would count the same steps twice, so the one with the most is used for the
# day. Other metrics are averaged over every reading.
TOTALS = ("steps", "sleep", "active_energy", "total_energy", "exercise_minutes")
_SUMMARISE = text(
    """
    INSERT INTO daily_summaries (patient_id, metric, day, value, low, high, samples, quality,
                                 by_hand)
    SELECT :patient, metric, local_day,
           CASE WHEN metric = ANY(:totals) THEN max(total) ELSE sum(total) / sum(n) END,
           min(lowest), max(highest),
           CASE WHEN metric = ANY(:totals)
                THEN (array_agg(n ORDER BY total DESC))[1] ELSE sum(n) END,
           'ok',
           CASE WHEN metric = ANY(:totals)
                THEN (array_agg(source ORDER BY total DESC))[1] = 'manual'
                ELSE bool_or(source = 'manual') END
    FROM (
        SELECT metric, local_day, source, sum(value) AS total, count(*) AS n,
               min(value) AS lowest, max(value) AS highest
        FROM measurements
        WHERE patient_id = :patient AND (metric <> 'sleep' OR detail = ANY(:asleep))
              AND (CAST(:days AS date[]) IS NULL OR local_day = ANY(CAST(:days AS date[])))
        GROUP BY metric, local_day, source, origin, connection_id
    ) per_device
    GROUP BY metric, local_day
    """
)
# Days that can't be compared fairly: too few heart readings, an implausible night, or the newest
# day, which stops part-way through. A total entered by hand is for a whole day.
_MARK_PARTIAL = text(
    """
    UPDATE daily_summaries SET quality = 'partial'
    WHERE patient_id = :patient
      AND (CAST(:days AS date[]) IS NULL OR day = ANY(CAST(:days AS date[])))
      AND (
        (metric = 'heart_rate' AND samples < :min_heart)
        OR (metric = 'sleep' AND (value < :sleep_low OR value > :sleep_high))
        OR (metric IN ('steps', 'heart_rate', 'active_energy', 'total_energy', 'exercise_minutes')
            AND day = (
                SELECT max(local_day) FROM measurements
                WHERE patient_id = :patient AND source <> 'manual'))
    )
    """
)


def _count(db: Session, patient_id: uuid.UUID) -> int:
    query = select(func.count()).select_from(Measurement)
    return db.scalar(query.where(Measurement.patient_id == patient_id)) or 0


def rebuild_summaries(
    db: Session, patient_id: uuid.UUID, changed: Iterable[date] | None = None
) -> None:
    """Rebuilds every day, or only the changed ones. Does not commit."""
    # Two rebuilds at once would each try to add the same days.
    db.execute(select(func.pg_advisory_xact_lock(func.hashtext(str(patient_id)))))
    days = None
    old = delete(DailySummary).where(DailySummary.patient_id == patient_id)
    if changed is not None:
        # The day that was the newest until now may have become a complete one.
        newest = db.scalar(
            select(func.max(DailySummary.day)).where(DailySummary.patient_id == patient_id)
        )
        days = sorted({*changed, *([newest] if newest else [])})
        old = old.where(DailySummary.day.in_(days))
    db.execute(old)
    shared = {"patient": patient_id, "days": days}
    db.execute(_SUMMARISE, shared | {"asleep": list(ASLEEP), "totals": list(TOTALS)})
    db.execute(
        _MARK_PARTIAL,
        shared
        | {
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


RANGES = LIMITS | {"sleep": (30, 960)}


def _checked_values(data: HandReading) -> dict[str, float]:
    """The metrics and values to store, once each is believable."""
    if isinstance(data, PressureReadingIn):
        if problem := pressure_problem(data.systolic, data.diastolic):
            message = "Check both numbers. The first (systolic) must be the higher one."
            raise AppError(422, problem, message)
        return {
            "blood_pressure_systolic": data.systolic,
            "blood_pressure_diastolic": data.diastolic,
        }
    low, high = RANGES[data.metric]
    if not low <= data.value <= high:
        message = f"Enter a value from {low:,} to {high:,}."
        raise AppError(422, "out_of_range", message)
    return {data.metric: data.value}


def add_reading(db: Session, patient: PatientProfile, data: HandReading) -> Measurement:
    """One reading typed in by the patient. It goes through the same checks as an imported one.

    Blood pressure is stored as two readings taken at the same moment; the first is returned.
    """
    values = _checked_values(data)
    if isinstance(data, DayReadingIn):
        at = datetime.combine(data.day, time(), IST)
        today = datetime.now(IST).date()
        if data.day > today or (data.metric == "steps" and data.day == today):
            message = "Steps are for a whole day, so choose a day that has ended."
            if data.metric == "sleep":
                message = "The day can't be in the future."
            raise AppError(422, "day_not_over", message)
    else:
        at = data.at
    day = at.astimezone(IST).date()
    if day.year < EARLIEST_YEAR:
        raise AppError(422, "too_old", "Choose a date from 2000 onwards.")
    added = []
    for metric, value in values.items():
        reading: Measurement | None = db.scalar(
            insert(Measurement)
            .values(
                patient_id=patient.id,
                metric=metric,
                start_at=at,
                end_at=at,
                local_day=day,
                value=value,
                source=BY_HAND,
                detail="asleep" if metric == "sleep" else None,
                received_at=datetime.now(UTC),
            )
            .on_conflict_do_nothing()
            .returning(Measurement)
        )
        if reading is None:
            db.rollback()
            message = "You already entered this. Delete the earlier entry to change it."
            raise AppError(409, "duplicate", message)
        added.append(reading)
    audit.record(db, "health.reading_added", patient.user_id, added[0].id)
    _refresh(db, patient.id)
    return added[0]


def readings_by_hand(db: Session, patient_id: uuid.UUID) -> list[Measurement]:
    query = select(Measurement).where(
        Measurement.patient_id == patient_id, Measurement.source == BY_HAND
    )
    return list(db.scalars(query.order_by(Measurement.start_at.desc()).limit(100)))


def delete_reading(db: Session, patient: PatientProfile, reading_id: uuid.UUID) -> None:
    """Only readings entered by hand can be deleted one by one. Blood pressure goes as a pair."""
    reading = db.scalar(
        select(Measurement).where(
            Measurement.id == reading_id,
            Measurement.patient_id == patient.id,
            Measurement.source == BY_HAND,
        )
    )
    if reading is None:
        raise AppError(404, "not_found", "This reading doesn't exist.")
    metrics = PRESSURES if reading.metric in PRESSURES else (reading.metric,)
    db.execute(
        delete(Measurement).where(
            Measurement.patient_id == patient.id,
            Measurement.source == BY_HAND,
            Measurement.metric.in_(metrics),
            Measurement.start_at == reading.start_at,
        )
    )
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
    for model in (Measurement, DailySummary, HealthImport, SyncRun, Alert):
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
    mine = DailySummary.patient_id == patient_id
    spans = (
        select(
            DailySummary.metric,
            func.min(DailySummary.day).label("first"),
            func.max(DailySummary.day).label("last"),
            func.count().label("days"),
        )
        .where(mine)
        .group_by(DailySummary.metric)
        .subquery()
    )
    query = (
        select(DailySummary, spans.c.first, spans.c.last, spans.c.days)
        .join(spans, spans.c.metric == DailySummary.metric)
        .where(mine, DailySummary.day >= spans.c.last - baselines.WINDOW_DAYS)
        .order_by(DailySummary.day)
    )
    rows: dict[str, list[DailySummary]] = {}
    span: dict[str, tuple[date, date, int]] = {}
    for row, first, last, days in db.execute(query):
        rows.setdefault(row.metric, []).append(row)
        span[row.metric] = (first, last, days)
    found = []
    for metric in Metric:
        if metric not in rows:
            continue
        first, last, days = span[metric]
        found.append(
            MetricOverview(
                metric=metric,
                unit=UNITS[metric],
                first_day=first,
                last_day=last,
                days=days,
                missing_days=(last - first).days + 1 - days,
                latest=_points(rows[metric], 1)[0],
            )
        )
    return found
