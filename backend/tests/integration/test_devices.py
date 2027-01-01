"""Connecting a phone or sensor, sending readings, and the newest readings shown from them."""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text

from app.services import live
from tests.health_export import IST, export, record
from tests.integration.conftest import Person

pytestmark = pytest.mark.integration

WATCH_APP = "com.sec.android.app.shealth"


def now() -> datetime:
    return datetime.now(IST).replace(microsecond=0)


def stamp(at: datetime) -> str:
    return at.isoformat()


def connect(patient: Person, label: str = "My phone") -> tuple[str, Person]:
    """Adds a phone on the website and types its code into the app."""
    made = patient.call("POST", "/patient/devices", json={"kind": "health_connect", "label": label})
    assert made.status_code == 201, made.text
    paired = patient.client.post("/api/v1/device/pair", json={"code": made.json()["code"]})
    assert paired.status_code == 200, paired.text
    phone = Person("phone", patient.client, {"Authorization": f"Bearer {paired.json()['token']}"})
    return made.json()["device"]["id"], phone


def sensor(patient: Person) -> str:
    body = {"kind": "bluetooth", "label": "Chest strap"}
    return patient.call("POST", "/patient/devices", json=body).json()["device"]["id"]


def send(phone: Person, *records: dict, removed: tuple[str, ...] = ()) -> dict:
    body = {"trigger": "manual", "records": records, "removed": removed}
    response = phone.call("POST", "/device/sync", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def heart(name: str, *samples: tuple[datetime, float]) -> dict:
    return {
        "type": "heart_rate",
        "id": name,
        "app": WATCH_APP,
        "hardware": "watch",
        "samples": [{"at": stamp(at), "value": value} for at, value in samples],
    }


def total(kind: str, name: str, start: datetime, end: datetime, value: float, **change) -> dict:
    return {
        "type": kind,
        "id": name,
        "app": WATCH_APP,
        "hardware": "watch",
        "start": stamp(start),
        "end": stamp(end),
        "value": value,
    } | change


def pressure(name: str, at: datetime, systolic: float, diastolic: float) -> dict:
    return {
        "type": "blood_pressure",
        "id": name,
        "app": WATCH_APP,
        "at": stamp(at),
        "systolic": systolic,
        "diastolic": diastolic,
    }


def newest(patient: Person) -> dict[str, dict]:
    return {r["metric"]: r for r in patient.call("GET", "/patient/live").json()["readings"]}


def test_a_code_connects_one_phone_once(patient, db):
    made = patient.call(
        "POST", "/patient/devices", json={"kind": "health_connect", "label": "My phone"}
    ).json()
    assert made["device"]["status"] == "waiting"
    code = made["code"]
    kept = db.execute(text("SELECT code_hash, token_hash FROM device_connections")).all()
    assert all(code not in (row.code_hash or "") for row in kept)

    paired = patient.client.post("/api/v1/device/pair", json={"code": code.lower()})
    assert paired.status_code == 200
    again = patient.client.post("/api/v1/device/pair", json={"code": code})
    assert (again.status_code, again.json()["error"]["code"]) == (422, "wrong_code")

    device = patient.call("GET", "/patient/devices").json()[0]
    assert device["status"] == "connected"
    assert "token" not in str(device)


def test_an_old_code_does_not_work_and_a_new_one_does(patient, db):
    made = patient.call(
        "POST", "/patient/devices", json={"kind": "health_connect", "label": "My phone"}
    ).json()
    db.execute(text("UPDATE device_connections SET code_expires_at = now() - interval '1 second'"))
    db.commit()
    late = patient.client.post("/api/v1/device/pair", json={"code": made["code"]})
    assert late.status_code == 422
    fresh = patient.call("POST", f"/patient/devices/{made['device']['id']}/code").json()
    assert fresh["code"] != made["code"]
    paired = patient.client.post("/api/v1/device/pair", json={"code": fresh["code"]})
    assert paired.status_code == 200


def test_codes_cannot_be_guessed_quickly(patient):
    answers = [
        patient.client.post("/api/v1/device/pair", json={"code": "AAAAAAAA"}).status_code
        for _ in range(11)
    ]
    assert answers == [422] * 10 + [429]


def test_sending_the_same_records_again_adds_nothing(patient):
    _, phone = connect(patient)
    at = now() - timedelta(hours=2)
    records = [heart("h1", (at, 70), (at + timedelta(minutes=1), 74))]
    first = send(phone, *records)
    assert (first["received"], first["added"], first["duplicates"]) == (2, 2, 0)
    assert first["origins"] == [WATCH_APP]
    second = send(phone, *records)
    assert (second["added"], second["duplicates"]) == (0, 2)


def test_a_record_that_grew_replaces_the_earlier_one(patient):
    _, phone = connect(patient)
    start = now().replace(hour=0, minute=0, second=0) - timedelta(days=1)
    send(phone, total("steps", "s1", start, start + timedelta(hours=8), 3000))
    grown = send(phone, total("steps", "s1", start, start + timedelta(hours=20), 9000))
    assert (grown["added"], grown["updated"]) == (0, 1)
    points = patient.call("GET", "/patient/health/trends/steps").json()["points"]
    assert [p["value"] for p in points] == [9000]


def test_two_apps_that_count_the_same_steps_are_not_added_up(patient):
    _, phone = connect(patient)
    start = now().replace(hour=6, minute=0, second=0) - timedelta(days=1)
    end = start + timedelta(hours=10)
    send(
        phone,
        total("steps", "a", start, end, 5000),
        total("steps", "b", start + timedelta(minutes=1), end, 5200, app="com.google.android.fit"),
    )
    points = patient.call("GET", "/patient/health/trends/steps").json()["points"]
    assert [p["value"] for p in points] == [5200]


def test_a_reading_already_imported_from_a_file_is_not_stored_twice(patient):
    at = now() - timedelta(days=2)
    file = export(record("HeartRate", at, 66))
    patient.call("POST", "/patient/health/imports", files={"file": ("export.xml", file)})
    _, phone = connect(patient)
    result = send(phone, heart("h1", (at, 66)))
    assert (result["added"], result["duplicates"]) == (0, 1)


def test_unbelievable_readings_are_refused_with_a_reason(patient):
    _, phone = connect(patient)
    at = now() - timedelta(hours=3)
    result = send(
        phone,
        heart("h1", (at, 400), (at + timedelta(days=3), 70), (at, 72)),
        pressure("p1", at, 80, 120),
        pressure("p2", at, 118, 76),
        total("steps", "s1", at, at + timedelta(minutes=1), 5000),
    )
    assert result["rejected"] == {
        "out_of_range": 1,
        "in_the_future": 1,
        "pressures_swapped": 1,
        "too_fast": 1,
    }
    assert result["added"] == 3
    readings = newest(patient)
    assert readings["blood_pressure_systolic"]["value"] == 118
    assert readings["blood_pressure_diastolic"]["value"] == 76


def test_a_record_deleted_on_the_phone_is_deleted_here(patient):
    _, phone = connect(patient)
    at = now() - timedelta(hours=1)
    send(phone, heart("h1", (at, 70)), heart("h2", (at - timedelta(minutes=5), 80)))
    result = send(phone, removed=("h1",))
    assert result["removed"] == 1
    assert newest(patient)["heart_rate"]["value"] == 80


def test_every_total_and_sleep_stage_reaches_the_live_page(patient):
    _, phone = connect(patient)
    today = now()
    start = today - timedelta(minutes=30)
    bed = (today - timedelta(days=1)).replace(hour=23, minute=0, second=0)
    parts = [("light", 60), ("deep", 90), ("rem", 30), ("awake", 15), ("light", 120)]
    stages, at = [], bed
    for stage, minutes in parts:
        end = at + timedelta(minutes=minutes)
        stages.append({"start": stamp(at), "end": stamp(end), "stage": stage})
        at = end
    send(
        phone,
        total("active_energy", "e1", start, today, 120),
        total("total_energy", "e2", start, today, 150),
        {
            "type": "exercise",
            "id": "x1",
            "app": WATCH_APP,
            "start": stamp(start),
            "end": stamp(today),
        },
        {
            "type": "sleep",
            "id": "z1",
            "app": WATCH_APP,
            "hardware": "watch",
            "start": stamp(bed),
            "end": stamp(at),
            "stages": stages,
        },
    )
    page = patient.call("GET", "/patient/live").json()
    totals = {t["metric"]: t["value"] for t in page["totals"]}
    assert totals == {"active_energy": 120, "total_energy": 150, "exercise_minutes": 30}
    night = page["night"]
    assert night["asleep_minutes"] == 300
    assert night["minutes"] == {"core": 180, "deep": 90, "rem": 30, "awake": 15}
    assert night["has_stages"] is True
    assert night["where"] == {"source": "watch", "origin": WATCH_APP, "device": "My phone"}
    assert len(patient.call("GET", "/patient/health/sleep").json()[0]["parts"]) == 5


def test_sleep_without_stages_is_not_given_any(patient):
    _, phone = connect(patient)
    end = now().replace(hour=6, minute=0, second=0) - timedelta(days=1)
    start = end - timedelta(hours=7)
    record_ = {
        "type": "sleep",
        "id": "z1",
        "app": WATCH_APP,
        "start": stamp(start),
        "end": stamp(end),
    }
    send(phone, record_)
    night = patient.call("GET", "/patient/live").json()["night"]
    assert (night["asleep_minutes"], night["has_stages"]) == (420, False)
    assert night["minutes"] == {"asleep": 420}


def test_only_a_sending_sensor_is_called_streaming(patient):
    _, phone = connect(patient)
    send(phone, heart("h1", (now(), 71)))
    assert newest(patient)["heart_rate"]["freshness"] == "recent"

    strap = sensor(patient)
    at = datetime.now(UTC)
    body = {"samples": [{"at": stamp(at), "value": 88}]}
    sent = patient.call("POST", f"/patient/devices/{strap}/samples", json=body)
    assert sent.status_code == 200, sent.text
    reading = newest(patient)["heart_rate"]
    assert (reading["value"], reading["freshness"]) == (88, "streaming")
    assert reading["position"] is None

    patient.call("POST", f"/patient/devices/{strap}/disconnect")
    assert newest(patient)["heart_rate"]["freshness"] == "recent"
    refused = patient.call("POST", f"/patient/devices/{strap}/samples", json=body)
    assert refused.status_code == 409


@pytest.mark.parametrize(
    ("metric", "age", "sending", "expected"),
    [
        ("heart_rate", timedelta(seconds=10), True, "streaming"),
        ("heart_rate", timedelta(seconds=90), True, "recent"),
        ("heart_rate", timedelta(seconds=10), False, "recent"),
        ("heart_rate", timedelta(hours=2), False, "old"),
        ("spo2", timedelta(hours=2), False, "recent"),
        ("spo2", timedelta(hours=30), False, "old"),
    ],
)
def test_freshness(metric, age, sending, expected):
    at = datetime.now(UTC)
    assert live.freshness(live.Metric(metric), at - age, at, sending) == expected


def test_stream_batches_close_together_are_one_line_in_the_history(patient):
    strap = sensor(patient)
    for offset in (30, 15, 0):
        at = datetime.now(UTC) - timedelta(seconds=offset)
        body = {"samples": [{"at": stamp(at), "value": 90}]}
        patient.call("POST", f"/patient/devices/{strap}/samples", json=body)
    runs = patient.call("GET", f"/patient/devices/{strap}/syncs").json()
    assert [(r["trigger"], r["received"], r["added"]) for r in runs] == [("stream", 3, 3)]


def test_disconnecting_stops_the_phone_at_once_and_keeps_readings(patient):
    device, phone = connect(patient)
    send(phone, heart("h1", (now(), 71)))
    assert patient.call("POST", f"/patient/devices/{device}/disconnect").status_code == 200
    refused = phone.call("POST", "/device/sync", json={"trigger": "manual", "records": []})
    assert refused.status_code == 401
    assert "heart_rate" in newest(patient)

    fresh = patient.call("POST", f"/patient/devices/{device}/code").json()
    assert (
        patient.client.post("/api/v1/device/pair", json={"code": fresh["code"]}).status_code == 200
    )


def test_removing_a_device_removes_only_what_it_sent(patient):
    device, phone = connect(patient)
    at = now() - timedelta(hours=1)
    send(phone, heart("h1", (at, 71)))
    patient.call(
        "POST",
        "/patient/health/readings",
        json={"metric": "heart_rate", "value": 60, "at": stamp(at - timedelta(hours=1))},
    )
    assert patient.call("DELETE", f"/patient/devices/{device}").status_code == 204
    assert newest(patient)["heart_rate"]["value"] == 60
    assert patient.call("GET", "/patient/devices").json() == []
    assert phone.call("GET", "/device/state").status_code == 401


def test_the_phone_reports_permissions_and_failures(patient):
    device, phone = connect(patient)
    state = {"permissions": ["steps", "heart_rate"], "background": True}
    assert phone.call("PUT", "/device/state", json=state).json()["background"] is True
    failed = {"trigger": "background", "error": "permission_missing"}
    assert phone.call("POST", "/device/sync/failed", json=failed).status_code == 204
    shown = patient.call("GET", "/patient/devices").json()[0]
    assert shown["permissions"] == ["heart_rate", "steps"]
    assert shown["last_error"] == "permission_missing"
    runs = patient.call("GET", f"/patient/devices/{device}/syncs").json()
    assert runs[0]["error"] == "permission_missing"
    send(phone)
    assert patient.call("GET", "/patient/devices").json()[0]["last_error"] is None


def test_a_phone_token_reads_nothing_and_reaches_nobody_else(patient, other):
    device, phone = connect(patient)
    for path in ("/patient/live", "/patient/devices", "/me", "/patient/health/overview"):
        assert phone.call("GET", path).status_code == 401, path
    assert other.call("GET", f"/patient/devices/{device}/syncs").status_code == 404
    assert other.call("POST", f"/patient/devices/{device}/disconnect").status_code == 404
    assert other.call("DELETE", f"/patient/devices/{device}").status_code == 404
    assert other.call("GET", "/patient/live").json()["readings"] == []


def test_history_and_single_readings_show_time_and_source(patient):
    _, phone = connect(patient)
    at = now() - timedelta(hours=5)
    send(phone, heart("h1", *[(at + timedelta(minutes=i), 60 + i) for i in range(10)]))
    chart = patient.call("GET", "/patient/live/history?metric=heart_rate&hours=24").json()
    assert sum(p["samples"] for p in chart["points"]) == 10
    assert min(p["low"] for p in chart["points"]) == 60
    empty = patient.call("GET", "/patient/live/history?metric=heart_rate&hours=1").json()
    assert empty["points"] == []
    rows = patient.call("GET", "/patient/health/measurements?metric=heart_rate&count=3").json()
    assert [r["value"] for r in rows] == [69, 68, 67]
    assert rows[0]["where"]["origin"] == WATCH_APP


def test_blood_pressure_by_hand_is_one_entry(patient):
    at = stamp(now() - timedelta(hours=1))
    body = {"metric": "blood_pressure", "systolic": 118, "diastolic": 76, "at": at}
    made = patient.call("POST", "/patient/health/readings", json=body)
    assert made.status_code == 201, made.text
    assert len(patient.call("GET", "/patient/health/readings").json()) == 2
    swapped = body | {"systolic": 70, "diastolic": 110}
    assert patient.call("POST", "/patient/health/readings", json=swapped).status_code == 422
    path = f"/patient/health/readings/{made.json()['id']}"
    assert patient.call("DELETE", path).status_code == 204
    assert patient.call("GET", "/patient/health/readings").json() == []


def test_an_export_brings_blood_pressure_energy_and_exercise(patient):
    at = now() - timedelta(days=3)
    file = export(
        record("BloodPressureSystolic", at, 121, unit="mmHg"),
        record("BloodPressureDiastolic", at, 79, unit="mmHg"),
        record("ActiveEnergyBurned", at, 41.84, minutes=10, unit="kJ"),
        record("AppleExerciseTime", at, 1, minutes=1, unit="min"),
    )
    sent = patient.call("POST", "/patient/health/imports", files={"file": ("export.xml", file)})
    assert sent.json()["added"] == 4, sent.text
    found = {m["metric"]: m["latest"]["value"] for m in newest_days(patient)}
    assert found["active_energy"] == pytest.approx(10)
    assert found["exercise_minutes"] == 1


def newest_days(patient: Person) -> list[dict]:
    return patient.call("GET", "/patient/health/overview").json()


def test_an_open_page_is_told_when_readings_arrive(patient, db):
    patient_id = db.scalar(
        text(
            "SELECT p.id FROM patient_profiles p JOIN users u ON u.id = p.user_id "
            "WHERE u.email = :e"
        ),
        {"e": patient.email},
    )

    async def listen() -> list[str]:
        events = live.watch(patient_id)
        seen = [await anext(events)]
        live.announce(patient_id)
        seen.append(await asyncio.wait_for(anext(events), 5))
        await events.aclose()
        return seen

    ready, changed = asyncio.run(listen())
    assert ready.startswith("event: ready")
    assert changed.startswith("event: changed\nid: ")
    assert changed.endswith("\ndata: {}\n\n")
