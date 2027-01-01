"""Readings typed in by the patient, alone and beside imported ones."""

from datetime import datetime, timedelta

import pytest

from app.services.directory import IST
from tests.health_export import START, at, export, record
from tests.integration.test_health_data import resting, send, trend

pytestmark = pytest.mark.integration


def moment(day: int, hour: int = 8) -> str:
    return at(day, hour).isoformat()


def day(number: int) -> str:
    return str(START + timedelta(days=number))


def add(person, **reading):
    return person.call("POST", "/patient/health/readings", json=reading)


def test_a_reading_appears_in_the_trend_and_can_be_deleted(patient, other):
    created = add(patient, metric="spo2", value=97.5, at=moment(0))
    assert created.status_code == 201, created.text
    [shown] = trend(patient, "spo2")
    assert (shown["value"], shown["by_hand"], shown["quality"]) == (97.5, True, "ok")

    path = f"/patient/health/readings/{created.json()['id']}"
    assert other.call("GET", "/patient/health/readings").json() == []
    assert other.call("DELETE", path).status_code == 404
    assert patient.call("DELETE", path).status_code == 204
    assert trend(patient, "spo2") == []
    assert patient.call("GET", "/patient/health/readings").json() == []


@pytest.mark.parametrize(
    ("reading", "code"),
    [
        ({"metric": "heart_rate", "value": 400, "at": moment(0)}, "out_of_range"),
        ({"metric": "spo2", "value": 101, "at": moment(0)}, "out_of_range"),
        ({"metric": "sleep", "value": 5, "day": day(0)}, "out_of_range"),
        ({"metric": "spo2", "value": 97, "at": "1999-01-01T08:00:00+05:30"}, "too_old"),
        ({"metric": "spo2", "value": 97, "at": "2099-01-01T08:00:00+05:30"}, None),
        ({"metric": "spo2", "value": 97, "at": "2026-10-01T08:00:00"}, None),
        ({"metric": "spo2", "value": 97}, None),
        ({"metric": "spo2", "value": "NaN", "at": moment(0)}, None),
        ({"metric": "hrv_sdnn", "value": 50, "at": moment(0)}, None),
        ({"metric": "steps", "value": 5000, "at": moment(0)}, None),
    ],
)
def test_impossible_readings_are_refused(patient, reading, code):
    response = add(patient, **reading)
    assert response.status_code == 422, response.text
    if code:
        assert response.json()["error"]["code"] == code
    assert patient.call("GET", "/patient/health/overview").json() == []


def test_steps_are_for_a_day_that_has_ended(patient):
    today = datetime.now(IST).date()
    unfinished = add(patient, metric="steps", value=4000, day=str(today))
    assert unfinished.json()["error"]["code"] == "day_not_over"
    yesterday = str(today - timedelta(days=1))
    assert add(patient, metric="steps", value=4000, day=yesterday).status_code == 201
    assert add(patient, metric="sleep", value=420, day=str(today)).status_code == 201


def test_the_same_day_or_moment_is_entered_once(patient):
    for reading in (
        {"metric": "steps", "value": 4000, "day": day(0)},
        {"metric": "spo2", "value": 97, "at": moment(0)},
    ):
        assert add(patient, **reading).status_code == 201
        assert add(patient, **reading | {"value": 98}).status_code == 409


def test_steps_by_hand_are_not_added_to_the_watchs(patient):
    walk = [record("StepCount", at(n, 9), 3000, minutes=30) for n in range(3)]
    send(patient, export(*walk))
    add(patient, metric="steps", value=2500, day=day(0))
    add(patient, metric="steps", value=9000, day=day(1))
    shown = [(p["value"], p["by_hand"]) for p in trend(patient, "steps")]
    assert shown == [(3000, False), (9000, True), (3000, False)]


def test_a_later_reading_by_hand_leaves_the_export_day_partial(patient):
    walk = [record("StepCount", at(n, 9), 3000, minutes=30) for n in range(3)]
    send(patient, export(*walk))
    add(patient, metric="spo2", value=97, at=moment(10))
    assert [p["quality"] for p in trend(patient, "steps")] == ["ok", "ok", "partial"]


def test_a_few_heart_readings_are_not_treated_as_a_whole_day(patient):
    add(patient, metric="heart_rate", value=80, at=moment(0))
    assert trend(patient, "heart_rate")[0]["quality"] == "partial"


def test_readings_by_hand_build_the_usual_range_and_can_raise_an_alert(patient):
    send(patient, export(*resting([60, 61, 59, 60, 62, 60, 61, 59, 60, 61, 60, 59, 60, 61])))
    for number in (14, 15):
        add(patient, metric="resting_heart_rate", value=95, at=moment(number))
    last = trend(patient, "resting_heart_rate")[-1]
    assert (last["position"], last["by_hand"]) == ("above", True)
    assert patient.call("GET", "/patient/alerts").json()
    assert [r["value"] for r in patient.call("GET", "/patient/health/readings").json()] == [95, 95]

    # Correcting the mistake takes the alert away again.
    for reading in patient.call("GET", "/patient/health/readings").json():
        patient.call("DELETE", f"/patient/health/readings/{reading['id']}")
    assert patient.call("GET", "/patient/alerts").json() == []


def test_deleting_all_health_data_includes_readings_by_hand(patient):
    add(patient, metric="spo2", value=97, at=moment(0))
    assert patient.call("DELETE", "/patient/health/data").status_code == 204
    assert patient.call("GET", "/patient/health/readings").json() == []
