"""Connecting phones and sensors, and taking in the readings they send."""

import secrets
import uuid
from collections import Counter
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import hash_token, new_refresh_token
from app.models import DeviceConnection, Measurement, PatientProfile, SyncRun, User
from app.schemas import devices as schemas
from app.services import alerts, audit, live, measurements, reading_rules

# Letters and digits that can't be mistaken for each other.
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 8
CODE_LIFE = timedelta(minutes=10)
MAX_DEVICES = 10
CHUNK = 1000
# Batches from a sensor that arrive this close together belong to one session in the history.
SAME_STREAM = timedelta(minutes=2)
STAGES = {"light": "core"}  # Health Connect's "light" sleep is what Apple calls "core"

Row = dict[str, Any]


def _mine(db: Session, patient_id: uuid.UUID, device_id: uuid.UUID) -> DeviceConnection:
    device = db.scalar(
        select(DeviceConnection).where(
            DeviceConnection.id == device_id, DeviceConnection.patient_id == patient_id
        )
    )
    if device is None:
        raise AppError(404, "not_found", "This device doesn't exist.")
    return device


def _new_code(device: DeviceConnection) -> str:
    code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
    device.code_hash = hash_token(code)
    device.code_expires_at = datetime.now(UTC) + CODE_LIFE
    return code


def add(
    db: Session, patient: PatientProfile, data: schemas.DeviceIn
) -> tuple[DeviceConnection, str | None]:
    """A phone waits for its code to be typed in. A sensor is connected by the web page itself."""
    count = db.scalar(
        select(func.count())
        .select_from(DeviceConnection)
        .where(DeviceConnection.patient_id == patient.id)
    )
    if (count or 0) >= MAX_DEVICES:
        message = f"You can keep {MAX_DEVICES} devices. Remove one you no longer use first."
        raise AppError(409, "too_many_devices", message)
    device = DeviceConnection(kind=data.kind, label=data.label, status="waiting", permissions=[])
    device.patient_id = patient.id
    code = None
    if data.kind == "health_connect":
        code = _new_code(device)
    else:
        device.status = "connected"
        device.connected_at = datetime.now(UTC)
        device.permissions = ["heart_rate"]
    db.add(device)
    db.flush()
    audit.record(db, "device.added", patient.user_id, device.id)
    db.commit()
    db.refresh(device)
    return device, code


def renew_code(
    db: Session, patient: PatientProfile, device_id: uuid.UUID
) -> tuple[DeviceConnection, str]:
    """A new code, for a phone never connected or one being connected again."""
    device = _mine(db, patient.id, device_id)
    if device.kind != "health_connect" or device.status == "connected":
        raise AppError(409, "already_connected", "This device doesn't need a code.")
    device.status = "waiting"
    code = _new_code(device)
    db.commit()
    db.refresh(device)
    return device, code


def reconnect_sensor(
    db: Session, patient: PatientProfile, device_id: uuid.UUID
) -> DeviceConnection:
    device = _mine(db, patient.id, device_id)
    if device.kind != "bluetooth":
        raise AppError(409, "needs_code", "Connect this phone with a new code.")
    device.status = "connected"
    device.connected_at = datetime.now(UTC)
    device.disconnected_at = None
    db.commit()
    db.refresh(device)
    return device


def for_patient(db: Session, patient_id: uuid.UUID) -> list[DeviceConnection]:
    query = select(DeviceConnection).where(DeviceConnection.patient_id == patient_id)
    return list(db.scalars(query.order_by(DeviceConnection.created_at.desc())))


def history(db: Session, patient_id: uuid.UUID, device_id: uuid.UUID) -> list[SyncRun]:
    _mine(db, patient_id, device_id)
    query = select(SyncRun).where(SyncRun.connection_id == device_id)
    return list(db.scalars(query.order_by(SyncRun.created_at.desc()).limit(50)))


def _disconnect(db: Session, device: DeviceConnection) -> None:
    device.status = "disconnected"
    device.disconnected_at = datetime.now(UTC)
    device.token_hash = device.code_hash = device.code_expires_at = None
    device.background = False


def disconnect(db: Session, patient: PatientProfile, device_id: uuid.UUID) -> DeviceConnection:
    """The phone's token stops working at once. Readings already received stay."""
    device = _mine(db, patient.id, device_id)
    _disconnect(db, device)
    audit.record(db, "device.disconnected", patient.user_id, device.id)
    db.commit()
    db.refresh(device)
    live.announce(patient.id)
    return device


def remove(db: Session, patient: PatientProfile, device_id: uuid.UUID) -> None:
    """Removes the device with its sync history and every reading it sent."""
    device = _mine(db, patient.id, device_id)
    sent = Measurement.connection_id == device.id
    days = set(db.scalars(select(Measurement.local_day).where(sent).distinct()))
    db.execute(delete(Measurement).where(sent))
    db.delete(device)
    db.flush()
    if days:
        measurements.rebuild_summaries(db, patient.id, days)
        alerts.evaluate(db, patient.id)
    audit.record(db, "device.removed", patient.user_id, device_id)
    db.commit()
    live.announce(patient.id)


# Called by the phone


def pair(db: Session, code: str) -> tuple[str, DeviceConnection]:
    """Swaps a code for a token. The code works once."""
    device = db.scalar(
        select(DeviceConnection)
        .where(DeviceConnection.code_hash == hash_token(code))
        .with_for_update()
    )
    now = datetime.now(UTC)
    if device is None or device.code_expires_at is None or device.code_expires_at < now:
        message = "This code is wrong or has expired. Get a new one on the Connected Devices page."
        raise AppError(422, "wrong_code", message)
    token, device.token_hash = new_refresh_token()
    device.code_hash = device.code_expires_at = None
    device.status = "connected"
    device.connected_at = datetime.now(UTC)
    device.disconnected_at = None
    device.last_error = None
    patient = db.get_one(PatientProfile, device.patient_id)
    audit.record(db, "device.connected", patient.user_id, device.id)
    db.commit()
    live.announce(device.patient_id)
    return token, device


def for_token(db: Session, token: str) -> DeviceConnection | None:
    """The connected device a token belongs to, as long as its owner's account is usable."""
    query = (
        select(DeviceConnection)
        .join(PatientProfile, PatientProfile.id == DeviceConnection.patient_id)
        .join(User, User.id == PatientProfile.user_id)
        .where(
            DeviceConnection.token_hash == hash_token(token),
            DeviceConnection.status == "connected",
            User.is_active,
            User.signup_pending.is_(False),
        )
    )
    return db.scalar(query)


def leave(db: Session, device: DeviceConnection) -> None:
    """The phone disconnects itself."""
    _disconnect(db, device)
    db.commit()
    live.announce(device.patient_id)


def set_state(db: Session, device: DeviceConnection, data: schemas.PhoneStateIn) -> None:
    """What the phone's owner allows at the moment. Permissions are changed only on the phone."""
    device.permissions = sorted(set(data.permissions))
    device.background = data.background
    db.commit()
    live.announce(device.patient_id)


def sync_failed(db: Session, device: DeviceConnection, data: schemas.SyncFailedIn) -> None:
    device.last_error = data.error
    run = SyncRun(connection_id=device.id, trigger=data.trigger, error=data.error)
    run.patient_id = device.patient_id
    db.add(run)
    db.commit()
    live.announce(device.patient_id)


def _rows(record: Any, now: datetime) -> Iterator[Row | str]:
    """The readings in one record. A string is the reason a reading was refused."""

    def row(
        metric: str, start: datetime, end: datetime, value: float, detail: str | None = None
    ) -> Row | str:
        minutes = (end - start).total_seconds() / 60
        problem = reading_rules.time_problem(start, end, now)
        if metric == "sleep":
            problem = problem or ("no_duration" if minutes <= 0 else None)
            day = end.date()
        else:
            problem = problem or reading_rules.value_problem(metric, value, minutes)
            day = start.date()
        return problem or {
            "metric": metric,
            "start_at": start,
            "end_at": end,
            "local_day": day,
            "value": value,
            "detail": detail,
        }

    match record:
        case schemas.HeartRateRecord():
            for sample in record.samples:
                yield row("heart_rate", sample.at, sample.at, sample.value)
        case schemas.MomentRecord():
            yield row(record.type, record.at, record.at, record.value)
        case schemas.PressureRecord():
            if problem := reading_rules.pressure_problem(record.systolic, record.diastolic):
                yield problem
                return
            yield row("blood_pressure_systolic", record.at, record.at, record.systolic)
            yield row("blood_pressure_diastolic", record.at, record.at, record.diastolic)
        case schemas.TotalRecord():
            yield row(record.type, record.start, record.end, record.value)
        case schemas.ExerciseRecord():
            minutes = (record.end - record.start).total_seconds() / 60
            yield row("exercise_minutes", record.start, record.end, minutes)
        case schemas.SleepRecord():
            # Without stages the whole session counts as sleep, which is all the app knows.
            whole = schemas.SleepStage(start=record.start, end=record.end, stage="asleep")
            for part in record.stages or [whole]:
                minutes = (part.end - part.start).total_seconds() / 60
                found = row(
                    "sleep", part.start, part.end, minutes, STAGES.get(part.stage, part.stage)
                )
                if isinstance(found, dict):  # every part belongs to the morning it ended on
                    found["local_day"] = record.end.date()
                yield found


def _key(row: Any) -> tuple[Any, ...]:
    get = row.get if isinstance(row, dict) else lambda name: getattr(row, name)
    return tuple(get(name) for name in ("metric", "start_at", "end_at", "value", "detail"))


def take_in(
    db: Session, device: DeviceConnection, records: list[Any], removed: list[str], run: SyncRun
) -> set[date]:
    """Checks and stores records, and counts the outcome on the run. Returns the days that changed.

    Sending a record again changes nothing. A record that changed on the phone replaces the one
    stored earlier, so a step count that grows through the day is never added up twice.
    """
    now = datetime.now(UTC)
    rejected: Counter[str] = Counter(run.rejected)
    incoming: dict[str, list[Row]] = {}
    origins = set(run.origins)
    for record in records:
        origins.add(record.app)
        kept = incoming.setdefault(record.id, [])
        for row in _rows(record, now):
            run.received += 1
            if isinstance(row, str):
                rejected[row] += 1
                continue
            kept.append(
                row
                | {
                    "patient_id": device.patient_id,
                    "connection_id": device.id,
                    "external_id": record.id,
                    "origin": record.app,
                    "source": record.hardware,
                    "received_at": now,
                }
            )

    stored: dict[str, list[Measurement]] = {}
    for old in db.scalars(
        select(Measurement).where(
            Measurement.connection_id == device.id,
            Measurement.external_id.in_([*incoming, *removed]),
        )
    ):
        stored.setdefault(str(old.external_id), []).append(old)

    days: set[date] = set()
    fresh: list[Row] = []
    replaced: list[uuid.UUID] = []
    for record_id, rows in incoming.items():
        before = stored.get(record_id, [])
        if before and {_key(row) for row in before} == {_key(row) for row in rows}:
            run.duplicates += len(rows)
            continue
        if before:
            replaced += [row.id for row in before]
            days |= {row.local_day for row in before}
            run.updated += len(rows)
        fresh += [row | {"_new": not before} for row in rows]
    for record_id in set(removed) - set(incoming):
        gone = stored.get(record_id, [])
        replaced += [row.id for row in gone]
        days |= {row.local_day for row in gone}
        run.removed += len(gone)
    if replaced:
        db.execute(delete(Measurement).where(Measurement.id.in_(replaced)))

    for start in range(0, len(fresh), CHUNK):
        part = fresh[start : start + CHUNK]
        new = sum(row.pop("_new") for row in part)
        stored_days = list(
            db.scalars(
                insert(Measurement)
                .values(part)
                .on_conflict_do_nothing()
                .returning(Measurement.local_day)
            )
        )
        skipped = len(part) - len(stored_days)  # the same reading from an export or another app
        run.duplicates += skipped
        run.added += max(new - skipped, 0)
        days |= set(stored_days)

    times = [time for rows in incoming.values() for row in rows for time in _span(row)]
    if times:
        run.first_at = min(times if run.first_at is None else [*times, run.first_at])
        run.last_at = max(times if run.last_at is None else [*times, run.last_at])
    run.rejected = dict(rejected)
    run.origins = sorted(origins)
    return days


def _span(row: Row) -> tuple[datetime, datetime]:
    return row["start_at"], row["end_at"]


def _new_run(device: DeviceConnection, trigger: str) -> SyncRun:
    run = SyncRun(
        connection_id=device.id,
        trigger=trigger,
        received=0,
        added=0,
        updated=0,
        duplicates=0,
        removed=0,
        rejected={},
        origins=[],
    )
    run.patient_id = device.patient_id
    return run


def sync(db: Session, device: DeviceConnection, data: schemas.SyncIn) -> SyncRun:
    """One batch from the phone."""
    # Batches from one phone are handled one at a time.
    db.execute(
        select(DeviceConnection.id).where(DeviceConnection.id == device.id).with_for_update()
    )
    run = _new_run(device, data.trigger)
    db.add(run)
    days = take_in(db, device, data.records, data.removed, run)
    if days:
        measurements.rebuild_summaries(db, device.patient_id, days)
        alerts.evaluate(db, device.patient_id)
    device.last_sync_at = datetime.now(UTC)
    device.last_error = None
    db.commit()
    db.refresh(run)
    live.announce(device.patient_id)
    return run


def stream(
    db: Session, patient: PatientProfile, device_id: uuid.UUID, samples: list[schemas.Sample]
) -> SyncRun:
    """Heart rate from a sensor sending right now. Batches close together are one session."""
    device = _mine(db, patient.id, device_id)
    if device.kind != "bluetooth" or device.status != "connected":
        raise AppError(409, "not_connected", "Connect this sensor first.")
    now = datetime.now(UTC)
    run = db.scalar(
        select(SyncRun)
        .where(
            SyncRun.connection_id == device.id,
            SyncRun.trigger == "stream",
            SyncRun.updated_at > now - SAME_STREAM,
        )
        .order_by(SyncRun.created_at.desc())
        .limit(1)
        .with_for_update()
    )
    if run is None:
        run = _new_run(device, "stream")
        db.add(run)
    records = [
        schemas.HeartRateRecord(
            type="heart_rate",
            id=str(uuid.uuid4()),
            app="pulseiq.web.bluetooth",
            hardware="other",
            samples=samples,
        )
    ]
    days = take_in(db, device, records, [], run)
    if days:
        measurements.rebuild_summaries(db, patient.id, days)
    device.last_sync_at = now
    run.updated_at = now
    db.commit()
    db.refresh(run)
    live.announce(patient.id)
    return run
