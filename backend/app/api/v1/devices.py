"""Connected devices, the readings they send, and the newest readings for the open page."""

import asyncio
import contextlib
import uuid
from typing import Annotated
from urllib.parse import urlsplit

import structlog
from fastapi import APIRouter, Depends, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import AwareDatetime

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.rate_limit import limit
from app.models import DeviceConnection
from app.policy.access import CurrentPatient, Db, patient_for_token
from app.schemas import devices as schemas
from app.schemas import live as live_schemas
from app.schemas.health import Metric
from app.services import devices, live

log = structlog.get_logger()
router = APIRouter(prefix="/patient", tags=["devices and live readings"])
phone_router = APIRouter(prefix="/device", tags=["phone app"])
_bearer = HTTPBearer(auto_error=False, scheme_name="Device token")


@router.get("/devices")
def list_devices(patient: CurrentPatient, db: Db) -> list[schemas.DeviceOut]:
    return [schemas.DeviceOut.model_validate(d) for d in devices.for_patient(db, patient.id)]


@router.post("/devices", status_code=201)
def add_device(data: schemas.DeviceIn, patient: CurrentPatient, db: Db) -> schemas.NewDevice:
    """A phone gets a code to type into the app. A Bluetooth sensor is connected at once."""
    limit("add-device", str(patient.id), 10, 600)
    device, code = devices.add(db, patient, data)
    return schemas.NewDevice(device=schemas.DeviceOut.model_validate(device), code=code)


@router.post("/devices/{device_id}/code")
def new_code(device_id: uuid.UUID, patient: CurrentPatient, db: Db) -> schemas.NewDevice:
    limit("add-device", str(patient.id), 10, 600)
    device, code = devices.renew_code(db, patient, device_id)
    return schemas.NewDevice(device=schemas.DeviceOut.model_validate(device), code=code)


@router.post("/devices/{device_id}/connect")
def reconnect_sensor(device_id: uuid.UUID, patient: CurrentPatient, db: Db) -> schemas.DeviceOut:
    """Only for a Bluetooth sensor the browser has just found again."""
    return schemas.DeviceOut.model_validate(devices.reconnect_sensor(db, patient, device_id))


@router.post("/devices/{device_id}/disconnect")
def disconnect(device_id: uuid.UUID, patient: CurrentPatient, db: Db) -> schemas.DeviceOut:
    """Stops the device at once. Readings already received are kept."""
    return schemas.DeviceOut.model_validate(devices.disconnect(db, patient, device_id))


@router.delete("/devices/{device_id}", status_code=204)
def remove(device_id: uuid.UUID, patient: CurrentPatient, db: Db) -> None:
    """Removes the device, its sync history and every reading it sent."""
    devices.remove(db, patient, device_id)


@router.get("/devices/{device_id}/syncs")
def sync_history(device_id: uuid.UUID, patient: CurrentPatient, db: Db) -> list[schemas.SyncOut]:
    return [schemas.SyncOut.model_validate(r) for r in devices.history(db, patient.id, device_id)]


@router.post("/devices/{device_id}/samples")
def stream_samples(
    device_id: uuid.UUID, data: schemas.StreamIn, patient: CurrentPatient, db: Db
) -> schemas.SyncOut:
    """Heart rate from a Bluetooth sensor that is connected to the open page."""
    limit("stream", str(patient.id), 30)
    return schemas.SyncOut.model_validate(devices.stream(db, patient, device_id, data.samples))


@router.get("/live")
def live_readings(patient: CurrentPatient, db: Db) -> live_schemas.LiveOut:
    """The newest reading of each kind, how fresh it is, and where it came from."""
    return live.latest(db, patient.id)


@router.get("/live/history")
def live_history(
    metric: Metric,
    patient: CurrentPatient,
    db: Db,
    hours: Annotated[int, Query(ge=1, le=168)] = 24,
) -> live_schemas.History:
    return live.history(db, patient.id, metric, hours)


@router.get(
    "/live/events",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}}},
)
def live_events(patient: CurrentPatient, db: Db) -> StreamingResponse:
    """Server-sent events that say "something changed". They never carry a reading.

    The stream ends after ten minutes, so a page that stays open has its login checked again.
    """
    limit("live-events", str(patient.id), 30)
    patient_id = patient.id
    db.close()  # the stream may stay open for minutes and must not hold a database connection
    return StreamingResponse(
        live.watch(patient_id),
        media_type="text/event-stream",
        headers={"X-Accel-Buffering": "no"},
    )


LOGIN_ENDED = 4401
TRY_LATER = 4429


def _from_our_pages(socket: WebSocket) -> bool:
    """Browsers let any website open a WebSocket, so the page's own address is checked here."""
    origin = socket.headers.get("origin")
    if origin is None:  # not a browser, and it still needs a valid token
        return True
    return origin in get_settings().cors_origins or urlsplit(origin).netloc == socket.headers.get(
        "host"
    )


async def _tell(socket: WebSocket, patient_id: uuid.UUID) -> None:
    async for kind, number in live.changes(patient_id):
        await socket.send_json({"type": kind, "number": number})


async def _until_gone(socket: WebSocket) -> None:
    with contextlib.suppress(WebSocketDisconnect):
        while True:
            await socket.receive_text()


async def _hang_up(socket: WebSocket, code: int = 1000) -> None:
    # The page may have left first, which is normal and not worth an error in the log.
    with contextlib.suppress(RuntimeError, WebSocketDisconnect):
        await socket.close(code)


@router.websocket("/live/socket")
async def live_socket(socket: WebSocket) -> None:
    """Says "something changed", never a reading. The page sends its access token as the first
    message, so the token is not in an address that a server may log. Ends after ten minutes."""
    if not _from_our_pages(socket):
        await socket.close(1008)
        return
    await socket.accept()
    try:
        async with asyncio.timeout(10):
            token = await socket.receive_text()
        patient_id = await run_in_threadpool(patient_for_token, token)
        await run_in_threadpool(limit, "live-events", str(patient_id), 30)
    except (TimeoutError, WebSocketDisconnect, KeyError):
        await _hang_up(socket, 1008)
        return
    except AppError as exc:
        await _hang_up(socket, LOGIN_ENDED if exc.status in (401, 403) else TRY_LATER)
        return
    tasks = {
        asyncio.create_task(_tell(socket, patient_id)),
        asyncio.create_task(_until_gone(socket)),
    }
    done, waiting = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    for task in waiting:
        task.cancel()
    await asyncio.gather(*waiting, return_exceptions=True)
    for task in done:
        if task.exception() is not None:
            log.warning("live_socket_failed", error_type=type(task.exception()).__name__)
    await _hang_up(socket)


@router.get("/health/measurements")
def stored_measurements(
    metric: Metric,
    patient: CurrentPatient,
    db: Db,
    before: AwareDatetime | None = None,
    count: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[live_schemas.MeasurementOut]:
    """Single readings with their time and source, newest first."""
    return live.stored(db, patient.id, metric, before, count)


@router.get("/health/sleep")
def sleep_nights(
    patient: CurrentPatient, db: Db, nights: Annotated[int, Query(ge=1, le=60)] = 14
) -> list[live_schemas.Night]:
    """The newest nights with the time spent in each stage, where the device recorded stages."""
    return live.nights(db, patient.id, nights)


# The phone app. Its token can send readings and nothing else.


def connected_phone(
    db: Db, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]
) -> DeviceConnection:
    device = devices.for_token(db, credentials.credentials) if credentials else None
    if device is None:
        raise AppError(401, "not_connected", "This phone isn't connected. Connect it again.")
    return device


Phone = Annotated[DeviceConnection, Depends(connected_phone)]


@phone_router.post("/pair")
def pair(data: schemas.PairIn, request: Request, db: Db) -> schemas.PairedOut:
    """Swaps the code from the Connected Devices page for this phone's own token."""
    limit("pair", request.client.host if request.client else "unknown", 10, 600)
    token, device = devices.pair(db, data.code)
    return schemas.PairedOut(token=token, label=device.label)


@phone_router.get("/state")
def phone_state(phone: Phone) -> schemas.DeviceOut:
    return schemas.DeviceOut.model_validate(phone)


@phone_router.put("/state")
def set_phone_state(data: schemas.PhoneStateIn, phone: Phone, db: Db) -> schemas.DeviceOut:
    """Which readings the owner allows at the moment, and whether background sync is on."""
    devices.set_state(db, phone, data)
    return schemas.DeviceOut.model_validate(phone)


@phone_router.post("/sync")
def sync(data: schemas.SyncIn, phone: Phone, db: Db) -> schemas.SyncOut:
    """Up to 1,000 records. Sending the same records again changes nothing."""
    limit("sync", str(phone.id), 120, 600)
    return schemas.SyncOut.model_validate(devices.sync(db, phone, data))


@phone_router.post("/sync/failed", status_code=204)
def sync_failed(data: schemas.SyncFailedIn, phone: Phone, db: Db) -> None:
    limit("sync-failed", str(phone.id), 20, 600)
    devices.sync_failed(db, phone, data)


@phone_router.post("/disconnect", status_code=204)
def leave(phone: Phone, db: Db) -> None:
    devices.leave(db, phone)
