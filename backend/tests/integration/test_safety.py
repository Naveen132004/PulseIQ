"""Alerts from imported data, and SOS including the ways it can go wrong."""

import uuid

import pytest
from sqlalchemy import text

from app.core.database import get_engine
from tests.health_export import at, export, record
from tests.integration.test_health_data import send

pytestmark = pytest.mark.integration


def unusual_last_days() -> bytes:
    """Twenty steady days, then two days with a high resting heart rate and low variability."""
    rows = []
    for day in range(22):
        odd = day >= 20
        rows.append(record("RestingHeartRate", at(day), 80 if odd else 59 + day % 3))
        rows.append(record("HeartRateVariabilitySDNN", at(day), 25 if odd else 49 + day % 3))
    return export(*rows)


def alerts(person) -> list[dict]:
    return person.call("GET", "/patient/alerts").json()


def test_an_import_raises_alerts_that_show_their_evidence(patient, other):
    send(patient, unusual_last_days())
    newest, earlier = alerts(patient)
    assert (newest["day"], newest["level"]) == ("2026-10-22", "important")
    assert (earlier["day"], earlier["level"]) == ("2026-10-21", "attention")
    assert newest["title"] == "2 readings outside your usual range"
    assert "not a diagnosis" in newest["message"] and "call 112" in newest["message"]
    signals = {s["metric"]: s for s in newest["evidence"]["signals"]}
    assert set(signals) == {"resting_heart_rate", "hrv_sdnn"}
    heart = signals["resting_heart_rate"]
    assert (heart["value"], heart["median"], heart["days_in_a_row"]) == (80, 60, 2)
    assert heart["low"] < 60 < heart["high"] < 80
    assert newest["evidence"]["steps"] == ["2 signals, lasting: important"]
    assert newest["engine_version"] == "context-1"

    assert alerts(other) == []
    url = f"/patient/alerts/{newest['id']}/acknowledge"
    assert other.call("POST", url, json={}).status_code == 404
    done = patient.call("POST", url, json={"feedback": "unexpected"}).json()
    assert done["acknowledged_at"] and done["feedback"] == "unexpected"
    assert patient.call("POST", url, json={"feedback": "maybe"}).status_code == 422

    # Importing again changes nothing, and what the patient acknowledged is kept.
    send(patient, unusual_last_days() + b" ")
    send(patient, export(record("RestingHeartRate", at(22), 60)))
    again = alerts(patient)
    assert [(a["day"], a["level"]) for a in again] == [
        ("2026-10-22", "important"),
        ("2026-10-21", "attention"),
    ]
    assert again[0]["feedback"] == "unexpected"

    assert patient.call("GET", "/patient/sos").json() == []  # an alert never starts an SOS
    patient.call("DELETE", "/patient/health/data")
    assert alerts(patient) == []


def test_context_the_patient_logged_changes_the_level(patient):
    onset = at(21).isoformat()
    symptom = {"name": "Fever", "severity": 4, "onset_at": onset}
    assert patient.call("POST", "/patient/symptoms", json=symptom).status_code == 201
    rows = [
        record("RestingHeartRate", at(day), 80 if day == 21 else 59 + day % 3) for day in range(22)
    ]
    send(patient, export(*rows))
    [alert] = alerts(patient)
    assert (alert["level"], alert["evidence"]["context"]) == ("attention", ["logged_symptoms"])
    assert "You also logged symptoms" in alert["message"]


# SOS


def start(person, **fields):
    body = {"client_event_id": str(uuid.uuid4())} | fields
    return person.call("POST", "/patient/sos", json=body)


def test_sos_starts_once_and_gives_a_link_for_helpers(patient, client):
    first = start(patient, latitude=13.0827, longitude=80.2707)
    assert first.status_code == 201, first.text
    event = first.json()
    assert (event["status"], event["has_location"], event["acknowledged_by"]) == (
        "active",
        True,
        [],
    )
    assert len(event["token"]) >= 40

    same_tap = patient.call(
        "POST", "/patient/sos", json={"client_event_id": str(uuid.uuid4())}
    ).json()
    assert same_tap["id"] == event["id"]  # a second press joins the SOS that is running
    assert len(patient.call("GET", "/patient/sos").json()) == 1

    link = f"/api/v1/public/sos/{event['token']}"
    seen = client.get(link)  # no login
    assert seen.status_code == 200
    assert seen.json() == {
        "patient_name": "Test Patient",
        "status": "active",
        "started_at": event["started_at"],
        "ended_at": None,
        "latitude": 13.0827,
        "longitude": 80.2707,
        "acknowledged_by": [],
    }
    assert client.post(f"{link}/acknowledge", json={"name": "  "}).status_code == 422
    for _ in range(2):  # answering twice counts once
        answered = client.post(f"{link}/acknowledge", json={"name": "Sample Friend"})
        assert answered.status_code == 200
    [helper] = patient.call("GET", "/patient/sos").json()[0]["acknowledged_by"]
    assert helper["name"] == "Sample Friend"


def test_a_retry_with_the_same_id_never_starts_a_second_sos(patient):
    body = {"client_event_id": str(uuid.uuid4())}
    first = patient.call("POST", "/patient/sos", json=body).json()
    patient.call("POST", f"/patient/sos/{first['id']}/cancel")
    retry = patient.call("POST", "/patient/sos", json=body).json()
    assert (retry["id"], retry["status"]) == (first["id"], "cancelled")
    assert start(patient).json()["id"] != first["id"]  # a new press starts a new one
    with get_engine().connect() as db:
        stored = db.execute(text("SELECT token, location FROM sos_events LIMIT 1")).one()
    assert first["token"].encode() not in bytes(stored.token)


def test_sos_can_be_ended_only_by_its_owner_and_only_once(patient, other, client):
    event = start(patient).json()
    assert event["has_location"] is False  # works when location is refused
    url = f"/patient/sos/{event['id']}"
    assert other.call("POST", f"{url}/cancel").status_code == 404
    assert patient.call("POST", f"{url}/explode").status_code == 422
    ended = patient.call("POST", f"{url}/resolve").json()
    assert ended["status"] == "resolved" and ended["ended_at"]
    assert patient.call("POST", f"{url}/cancel").status_code == 409

    link = f"/api/v1/public/sos/{event['token']}"
    assert client.get(link).json()["status"] == "resolved"  # helpers can see it has ended
    assert client.post(f"{link}/acknowledge", json={"name": "Late"}).status_code == 409
    with get_engine().begin() as db:
        db.execute(text("UPDATE sos_events SET ended_at = now() - interval '25 hours'"))
    assert client.get(link).status_code == 404


@pytest.mark.parametrize("token", ["wrong", "a" * 43, str(uuid.uuid4())])
def test_a_guessed_link_shows_nothing(patient, client, token):
    start(patient)
    assert client.get(f"/api/v1/public/sos/{token}").status_code == 404
    assert (
        client.post(f"/api/v1/public/sos/{token}/acknowledge", json={"name": "X"}).status_code
        == 404
    )


@pytest.mark.parametrize(
    "bad",
    [
        {"latitude": 13.0},
        {"latitude": 95, "longitude": 80},
        {"client_event_id": "not-an-id"},
    ],
)
def test_invalid_sos_requests_start_nothing(patient, bad):
    assert start(patient, **bad).status_code == 422
    assert patient.call("GET", "/patient/sos").json() == []


def test_sos_does_not_depend_on_the_engine_or_any_health_data(patient):
    """A patient with no readings, no contacts and no alerts can still start an SOS."""
    assert alerts(patient) == []
    assert start(patient).status_code == 201
