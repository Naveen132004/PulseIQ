"""Importing an Apple Health export, daily summaries, usual ranges and lifestyle logs."""

from datetime import UTC, datetime, timedelta

import pytest

from tests.health_export import START, at, export, record, zipped
from tests.integration.test_care import book

pytestmark = pytest.mark.integration


def send(person, content: bytes, name: str = "export.xml"):
    return person.call("POST", "/patient/health/imports", files={"file": (name, content)})


def trend(person, metric: str) -> list[dict]:
    return person.call("GET", f"/patient/health/trends/{metric}").json()["points"]


def resting(values: list[float]) -> list[str]:
    return [record("RestingHeartRate", at(day), value) for day, value in enumerate(values)]


def test_importing_the_same_file_twice_adds_nothing(patient, other):
    file = export(
        *resting([60, 61, 59]),
        record("RestingHeartRate", at(0), 60),  # the same reading twice in one file
        record("HeartRate", at(0), 400),
        record("Height", at(0), 170, unit="cm"),
    )
    first = send(patient, zipped(file), "export.zip")
    assert first.status_code == 201, first.text
    assert first.json() | {"id": 0, "created_at": 0} == {
        "id": 0,
        "created_at": 0,
        "source": "apple_health_export",
        "records_seen": 6,
        "added": 3,
        "duplicates": 1,
        "unsupported": 1,
        "rejected": {"out_of_range": 1},
        "first_at": "2026-10-01T02:30:00Z",
        "last_at": "2026-10-03T02:30:00Z",
    }
    again = send(patient, file).json()
    assert (again["added"], again["duplicates"]) == (0, 4)

    more = send(patient, export(*resting([60, 61, 59, 62]))).json()
    assert (more["added"], more["duplicates"]) == (1, 3)
    assert len(trend(patient, "resting_heart_rate")) == 4
    assert len(patient.call("GET", "/patient/health/imports").json()) == 3

    assert other.call("GET", "/patient/health/overview").json() == []
    assert trend(other, "resting_heart_rate") == []


@pytest.mark.parametrize("content", [b"hello", b"<html/>", zipped(b"<HealthData/>", "a.txt")])
def test_a_file_that_is_not_an_export_is_refused(patient, content):
    response = send(patient, content)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "unreadable_export"
    assert patient.call("GET", "/patient/health/imports").json() == []


def test_a_damaged_file_stores_nothing(patient):
    file = export(*resting([60] * 50))
    assert send(patient, file[: len(file) // 2]).status_code == 422
    assert patient.call("GET", "/patient/health/overview").json() == []


def test_steps_and_sleep_are_not_counted_twice(patient):
    send(
        patient,
        export(
            # The phone and the watch counted the same walk.
            record("StepCount", at(0, 9), 1000, minutes=20, source="Sample Watch"),
            record("StepCount", at(0, 18), 2000, minutes=30, source="Sample Watch"),
            record("StepCount", at(0, 9), 900, minutes=20, source="Sample iPhone"),
            record("StepCount", at(1, 9), 500, minutes=20),
            # A night that ends on day 1: awake time and time in bed are not sleep.
            record("Sleep", at(0, 23), "AsleepCore", minutes=240),
            record("Sleep", at(1, 3), "Awake", minutes=10),
            record("Sleep", at(1, 3, 10), "AsleepREM", minutes=120),
            record("Sleep", at(0, 23), "InBed", minutes=400, source="Sample iPhone"),
        ),
    )
    steps = trend(patient, "steps")
    assert [(p["value"], p["quality"]) for p in steps] == [(3000, "ok"), (500, "partial")]
    [night] = trend(patient, "sleep")
    assert (night["day"], night["value"], night["quality"]) == ("2026-10-02", 360, "ok")


def test_days_with_too_little_data_are_marked_partial(patient):
    full = [record("HeartRate", at(0, 0, minute=i), 60 + i % 5) for i in range(30)]
    send(
        patient,
        export(
            *full,
            record("HeartRate", at(1), 90),
            record("HeartRate", at(2), 70),
            record("Sleep", at(0, 23), "AsleepCore", minutes=45),
        ),
    )
    heart = trend(patient, "heart_rate")
    assert [p["quality"] for p in heart] == ["ok", "partial", "partial"]
    assert (heart[0]["value"], heart[0]["low"], heart[0]["high"], heart[0]["samples"]) == (
        62,
        60,
        64,
        30,
    )
    assert trend(patient, "sleep")[0]["quality"] == "partial"


def test_each_day_is_compared_with_the_days_before_it_only(patient):
    send(patient, export(*resting([60, 61, 59, 60, 62, 60, 61, 59, 60, 60, 90])))
    points = trend(patient, "resting_heart_rate")
    assert [p["baseline"] for p in points[:7]] == [None] * 7
    assert [p["position"] for p in points[7:]] == ["within", "within", "within", "above"]
    usual = points[-1]["baseline"]
    assert (usual["median"], usual["days_used"]) == (60, 10)

    # A later import of newer days must not change what earlier days were compared with.
    send(patient, export(*resting([60, 61, 59, 60, 62, 60, 61, 59, 60, 60, 90, 95, 96, 97])))
    assert trend(patient, "resting_heart_rate")[:11] == points

    [line] = patient.call("GET", "/patient/health/overview").json()
    assert (line["metric"], line["unit"], line["days"], line["missing_days"]) == (
        "resting_heart_rate",
        "bpm",
        14,
        0,
    )
    assert line["latest"]["value"] == 97


def test_gaps_are_reported_and_partial_days_are_left_out_of_the_range(patient):
    readings = resting([60] * 8)
    del readings[3:5]
    night = [record("Sleep", at(d, 23), "AsleepCore", minutes=420) for d in range(9)]
    night[2] = record("Sleep", at(2, 23), "AsleepCore", minutes=30)
    send(patient, export(*readings, *night))
    lines = {x["metric"]: x for x in patient.call("GET", "/patient/health/overview").json()}
    assert (lines["resting_heart_rate"]["days"], lines["resting_heart_rate"]["missing_days"]) == (
        6,
        2,
    )
    last_night = trend(patient, "sleep")[-1]
    assert last_night["baseline"]["days_used"] == 7  # eight earlier nights, one of them partial
    assert last_night["baseline"]["median"] == 420


def test_all_imported_data_can_be_deleted(patient, other):
    send(patient, export(*resting([60, 61])))
    send(other, export(*resting([70])))
    assert patient.call("DELETE", "/patient/health/data").status_code == 204
    assert patient.call("GET", "/patient/health/overview").json() == []
    assert patient.call("GET", "/patient/health/imports").json() == []
    assert len(trend(other, "resting_heart_rate")) == 1


def test_a_doctor_sees_daily_summaries_only_with_consent(patient, doctor):
    send(patient, export(*resting([60, 61])))
    book(patient, doctor)
    patient_id = doctor.call("GET", "/doctor/appointments").json()[0]["patient_id"]
    url = f"/doctor/patients/{patient_id}/measurements"
    assert doctor.call("GET", url).status_code == 403
    consent = {"doctor_id": doctor.id, "scopes": ["measurements"]}
    assert patient.call("POST", "/patient/consents", json=consent).status_code == 204
    [line] = doctor.call("GET", url).json()
    assert (line["metric"], line["days"]) == ("resting_heart_rate", 2)
    seen = patient.call("GET", "/patient/access-history").json()
    assert [entry["data_category"] for entry in seen] == ["measurements"]


# Lifestyle logs

LOGS = [
    {"kind": "water", "amount": 250},
    {"kind": "water", "amount": 500},
    {"kind": "meal", "label": "Idli and sambar", "detail": "breakfast", "amount": 300},
    {"kind": "meal", "label": "Fruit", "detail": "snack"},
    {"kind": "activity", "label": "Walk", "detail": "moderate", "amount": 30},
    {"kind": "sleep", "amount": 420, "detail": "4"},
]


def test_lifestyle_logs_add_up_for_the_day(patient, other):
    for log in LOGS:
        assert patient.call("POST", "/patient/lifestyle", json=log).status_code == 201
    yesterday = (datetime.now(UTC) - timedelta(days=1)).isoformat()
    patient.call(
        "POST", "/patient/lifestyle", json={"kind": "water", "amount": 100, "at": yesterday}
    )

    today = patient.call("GET", "/patient/lifestyle").json()
    assert today["totals"] | {"day": 0} == {
        "day": 0,
        "water_ml": 750,
        "calories": 300,
        "meals": 2,
        "activity_minutes": 30,
        "sleep_minutes": 420,
        "protein_g": 0,
        "carbs_g": 0,
        "fat_g": 0,
    }
    assert (today["water_goal_ml"], len(today["entries"])) == (2000, 6)

    week = patient.call("GET", "/patient/lifestyle/week").json()
    assert [d["water_ml"] for d in week][-2:] == [100, 750]
    assert len(week) == 7

    entry = today["entries"][0]["id"]
    assert other.call("GET", "/patient/lifestyle").json()["entries"] == []
    assert other.call("DELETE", f"/patient/lifestyle/{entry}").status_code == 404
    assert patient.call("DELETE", f"/patient/lifestyle/{entry}").status_code == 204
    assert len(patient.call("GET", "/patient/lifestyle").json()["entries"]) == 5


@pytest.mark.parametrize(
    "bad",
    [
        {"kind": "water", "amount": 5},
        {"kind": "water", "amount": 9000},
        {"kind": "meal", "label": "", "detail": "lunch"},
        {"kind": "meal", "label": "Rice", "detail": "feast"},
        {"kind": "activity", "label": "Run", "detail": "moderate", "amount": 2000},
        {"kind": "sleep", "amount": 420, "detail": "9"},
        {"kind": "mood", "amount": 1},
        {"kind": "water", "amount": 250, "at": "2031-01-01T00:00:00Z"},
        {"kind": "water", "amount": 250, "at": "2020-01-01T00:00:00Z"},
    ],
)
def test_invalid_lifestyle_logs_are_refused(patient, bad):
    assert patient.call("POST", "/patient/lifestyle", json=bad).status_code == 422
    assert patient.call("GET", "/patient/lifestyle").json()["entries"] == []


def test_the_test_data_starts_in_the_past():
    assert datetime.now(UTC).date() > START
