"""The newest readings, and telling open pages that something new has arrived.

Most readings reach PulseIQ minutes or hours after they were taken, because the watch syncs with
its own app first. Only a connected Bluetooth sensor sends them as they happen, and only those are
called streaming.
"""

import asyncio
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta
from typing import Literal

import redis
import redis.asyncio
import structlog
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.rate_limit import get_redis
from app.models import DeviceConnection, Measurement
from app.schemas.health import UNITS, Metric
from app.schemas.live import (
    DayTotal,
    Freshness,
    History,
    HistoryPoint,
    LiveOut,
    LiveReading,
    MeasurementOut,
    Night,
    SleepPart,
    Where,
)
from app.services import measurements
from app.services.directory import IST
from app.services.reading_rules import ASLEEP

log = structlog.get_logger()

MOMENTS = (
    Metric.HEART_RATE,
    Metric.RESTING_HEART_RATE,
    Metric.SPO2,
    Metric.SYSTOLIC,
    Metric.DIASTOLIC,
    Metric.RESPIRATORY_RATE,
    Metric.WEIGHT,
)
TOTALS = (Metric.STEPS, Metric.ACTIVE_ENERGY, Metric.TOTAL_ENERGY, Metric.EXERCISE)
# A single heart rate can't be compared with the average of a whole day.
NOT_COMPARED = (Metric.HEART_RATE,)
STREAMING_FOR = timedelta(seconds=45)
RECENT_FOR = {Metric.HEART_RATE: timedelta(hours=1), Metric.WEIGHT: timedelta(days=7)}
RECENT_FOR_OTHERS = timedelta(hours=24)
MAX_POINTS = 240
KEEP_ALIVE_SECONDS = 20
WATCH_FOR = timedelta(minutes=10)
GATHER_SECONDS = 1  # changes this close together are told once
COUNT_KEPT_SECONDS = 7 * 86_400


def _where(row: Measurement, devices: dict[uuid.UUID, DeviceConnection]) -> Where:
    device = devices.get(row.connection_id) if row.connection_id else None
    return Where.model_validate(
        {"source": row.source, "origin": row.origin, "device": device.label if device else None}
    )


def _devices(db: Session, patient_id: uuid.UUID) -> dict[uuid.UUID, DeviceConnection]:
    query = select(DeviceConnection).where(DeviceConnection.patient_id == patient_id)
    return {device.id: device for device in db.scalars(query)}


def freshness(metric: Metric, measured_at: datetime, now: datetime, from_sensor: bool) -> Freshness:
    age = now - measured_at
    if from_sensor and age <= STREAMING_FOR:
        return "streaming"
    return "recent" if age <= RECENT_FOR.get(metric, RECENT_FOR_OTHERS) else "old"


# One look into the index per metric. Sorting every heart rate to find the newest would be slow.
_NEWEST = text(
    """
    SELECT newest.* FROM unnest(CAST(:metrics AS text[])) AS wanted(metric)
    CROSS JOIN LATERAL (
        SELECT * FROM measurements
        WHERE patient_id = :patient AND metric = wanted.metric
        ORDER BY local_day DESC, start_at DESC LIMIT 1
    ) newest
    """
)


def latest(db: Session, patient_id: uuid.UUID) -> LiveOut:
    now = datetime.now(UTC)
    today = now.astimezone(IST).date()
    devices = _devices(db, patient_id)
    newest = {row.metric: row.latest for row in measurements.overview(db, patient_id)}
    wanted = {"metrics": [metric.value for metric in MOMENTS], "patient": patient_id}
    found = db.scalars(select(Measurement).from_statement(_NEWEST), wanted)
    rows = {row.metric: row for row in found}
    readings = []
    for metric in MOMENTS:
        row = rows.get(metric)
        if row is None:
            continue
        device = devices.get(row.connection_id) if row.connection_id else None
        sending = device is not None and device.kind == "bluetooth" and device.status == "connected"
        day = None if metric in NOT_COMPARED else newest.get(metric)
        readings.append(
            LiveReading(
                metric=metric,
                unit=UNITS[metric],
                value=row.value,
                measured_at=row.start_at,
                received_at=row.received_at,
                freshness=freshness(metric, row.start_at, now, sending),
                where=_where(row, devices),
                baseline=day.baseline if day else None,
                position=day.position if day else None,
            )
        )
    totals = [
        DayTotal(
            metric=metric,
            unit=UNITS[metric],
            day=newest[metric].day,
            is_today=newest[metric].day == today,
            value=newest[metric].value,
            complete=newest[metric].quality == "ok",
            baseline=newest[metric].baseline,
            position=newest[metric].position,
        )
        for metric in TOTALS
        if metric in newest
    ]
    night = next(iter(nights(db, patient_id, 1)), None)
    return LiveOut(now=now, readings=readings, totals=totals, night=night)


def nights(db: Session, patient_id: uuid.UUID, count: int) -> list[Night]:
    """The newest nights with their stages, newest first.

    When two devices recorded the same night, the one that saw more sleep is used, as in the
    daily summary.
    """
    mine = (Measurement.patient_id == patient_id, Measurement.metric == "sleep")
    days = list(
        db.scalars(
            select(Measurement.local_day)
            .where(*mine, Measurement.detail.in_(ASLEEP))
            .distinct()
            .order_by(Measurement.local_day.desc())
            .limit(count)
        )
    )
    by_night: dict[date, dict[tuple[object, ...], list[Measurement]]] = {day: {} for day in days}
    query = select(Measurement).where(*mine, Measurement.local_day.in_(days))
    for row in db.scalars(query.order_by(Measurement.start_at)):
        recorder = (row.source, row.origin, row.connection_id)
        by_night[row.local_day].setdefault(recorder, []).append(row)
    devices = _devices(db, patient_id)
    found = []
    for day, recorders in by_night.items():
        rows = max(recorders.values(), key=_asleep)
        # Time in bed covers the whole night, so it would hide the stages inside it.
        shown = [row for row in rows if row.detail != "in_bed"]
        minutes: dict[str, float] = {}
        for row in rows:
            minutes[str(row.detail)] = minutes.get(str(row.detail), 0) + row.value
        found.append(
            Night.model_validate(
                {
                    "day": day,
                    "start": shown[0].start_at,
                    "end": max(row.end_at for row in shown),
                    "asleep_minutes": _asleep(rows),
                    "minutes": minutes,
                    "has_stages": any(row.detail in ("core", "deep", "rem") for row in rows),
                    "parts": [
                        SleepPart.model_validate(
                            {"stage": row.detail, "start": row.start_at, "end": row.end_at}
                        )
                        for row in shown
                    ],
                    "where": _where(shown[0], devices),
                }
            )
        )
    return found


def _asleep(rows: list[Measurement]) -> float:
    return sum(row.value for row in rows if row.detail in ASLEEP)


_BUCKETS = text(
    """
    SELECT date_bin(make_interval(secs => :width), start_at, :since) AS at,
           avg(value) AS value, min(value) AS low, max(value) AS high, count(*) AS samples
    FROM measurements
    WHERE patient_id = :patient AND metric = :metric
      AND local_day >= CAST(:since AS date) - 1
      AND start_at >= :since AND start_at <= :until
    GROUP BY 1 ORDER BY 1
    """
)


def history(db: Session, patient_id: uuid.UUID, metric: Metric, hours: int) -> History:
    """Readings from the last hours, averaged into short steps so a long span stays readable."""
    until = datetime.now(UTC)
    since = until - timedelta(hours=hours)
    rows = db.execute(
        _BUCKETS,
        {
            "width": max(hours * 3600 / MAX_POINTS, 1),
            "patient": patient_id,
            "metric": metric.value,
            "since": since,
            "until": until,
        },
    )
    points = [HistoryPoint.model_validate(dict(row)) for row in rows.mappings()]
    return History(metric=metric, unit=UNITS[metric], since=since, until=until, points=points)


def stored(
    db: Session, patient_id: uuid.UUID, metric: Metric, before: datetime | None, count: int
) -> list[MeasurementOut]:
    """Single readings with their source, newest first."""
    query = select(Measurement).where(
        Measurement.patient_id == patient_id, Measurement.metric == metric
    )
    if before:
        query = query.where(Measurement.start_at < before)
    rows = list(db.scalars(query.order_by(Measurement.start_at.desc()).limit(count)))
    devices = _devices(db, patient_id)
    return [
        MeasurementOut(
            id=row.id,
            metric=metric,
            unit=UNITS[metric],
            value=row.value,
            start_at=row.start_at,
            end_at=row.end_at,
            detail=row.detail,
            where=_where(row, devices),
        )
        for row in rows
    ]


# Telling open pages


def _channel(patient_id: uuid.UUID) -> str:
    return f"live:{get_settings().environment}:{patient_id}"


def announce(patient_id: uuid.UUID) -> None:
    """Says that something changed, with a rising number. The channel carries no health value."""
    channel = _channel(patient_id)
    try:
        number = get_redis().incr(f"{channel}:count")
        get_redis().expire(f"{channel}:count", COUNT_KEPT_SECONDS)
        get_redis().publish(channel, str(number))
    except redis.RedisError as exc:  # open pages also ask again by themselves
        log.warning("live_announce_failed", error_type=type(exc).__name__)


Told = tuple[Literal["ready", "changed", "still_here"], int]


async def changes(patient_id: uuid.UUID) -> AsyncIterator[Told]:
    """What one open page is told. The number lets it skip what it already knows, and notice after
    a broken connection that it missed something. It ends by itself, and the page then connects
    again, which checks the login again."""
    client = redis.asyncio.Redis.from_url(get_settings().redis_url, socket_connect_timeout=3)
    channel = _channel(patient_id)
    ends = datetime.now(UTC) + WATCH_FOR
    try:
        async with client.pubsub() as listener:
            await listener.subscribe(channel)
            await listener.get_message(timeout=3)  # the reply that says listening has begun
            number = int(await client.get(f"{channel}:count") or 0)
            yield "ready", number
            while datetime.now(UTC) < ends:
                message = await listener.get_message(
                    ignore_subscribe_messages=True, timeout=KEEP_ALIVE_SECONDS
                )
                if message is None:
                    yield "still_here", number
                    continue
                await asyncio.sleep(GATHER_SECONDS)
                while later := await listener.get_message(ignore_subscribe_messages=True):
                    message = later
                number = int(message["data"])
                yield "changed", number
    finally:
        await client.aclose()


async def watch(patient_id: uuid.UUID) -> AsyncIterator[str]:
    """The same as server-sent events, for a page whose network blocks WebSockets."""
    async for kind, number in changes(patient_id):
        yield (
            ": still here\n\n"
            if kind == "still_here"
            else (f"event: {kind}\nid: {number}\ndata: {{}}\n\n")
        )
