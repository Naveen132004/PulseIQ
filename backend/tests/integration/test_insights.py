"""One day explained, and the timeline."""

import pytest

from tests.health_export import at, export, record
from tests.integration.test_health_data import send
from tests.integration.test_safety import unusual_last_days

pytestmark = pytest.mark.integration


def insights(person, day: str | None = None) -> dict:
    response = person.call("GET", "/patient/insights", params={"day": day} if day else {})
    assert response.status_code == 200, response.text
    return response.json()


def test_with_no_readings_it_says_so(patient):
    found = insights(patient)
    assert (found["day"], found["level"], found["changes"]) == (None, None, [])
    assert "no complete days" in found["summary"]


def test_a_change_shows_its_range_its_reliability_and_what_else_was_on_record(patient, other):
    send(patient, unusual_last_days())
    started = at(15).date().isoformat()
    for path, item in (
        ("medications", {"name": "Madeupazole", "start_date": started}),
        ("medications", {"name": "Longtermol", "start_date": "2026-01-01"}),
        ("conditions", {"name": "Asthma", "status": "active"}),
    ):
        saved = patient.call("POST", f"/patient/{path}", json=item)
        assert saved.status_code == 201, saved.text
    found = insights(patient)
    assert (found["day"], found["level"]) == ("2026-10-22", "important")
    changes = {change["metric"]: change for change in found["changes"]}
    heart = changes["resting_heart_rate"]
    assert (heart["direction"], heart["days_in_a_row"], heart["raises_alerts"]) == (
        "above",
        2,
        True,
    )
    assert heart["low"] < heart["median"] < heart["high"] < heart["value"]
    assert heart["reliability"] == {"level": "good", "reasons": []}
    texts = " ".join(item["text"] for item in found["background"])
    assert "You started Madeupazole" in texts
    assert "on your list that day: Longtermol" in texts
    assert "Asthma" in texts
    # Background is shown beside the level and never changes it.
    alert = patient.call("GET", "/patient/alerts").json()[0]
    assert alert["level"] == found["level"]
    assert alert["evidence"]["steps"] == found["steps"]

    earlier = insights(patient, "2026-10-10")
    assert (earlier["level"], earlier["changes"]) == (None, [])
    assert "resting_heart_rate" in earlier["steady"]
    assert insights(other)["day"] is None


def test_a_young_baseline_is_called_limited(patient):
    rows = [record("RestingHeartRate", at(day), 90 if day == 8 else 60) for day in range(9)]
    send(patient, export(*rows))
    [change] = insights(patient)["changes"]
    assert change["reliability"]["level"] == "limited"
    assert "8 earlier days" in change["reliability"]["reasons"][0]
    assert insights(patient, at(3).date().isoformat())["learning"] == ["resting_heart_rate"]


def test_a_week_is_compared_with_the_four_before_it(patient):
    rows = [record("RestingHeartRate", at(day), 66 if day >= 15 else 60) for day in range(22)]
    send(patient, export(*rows))
    [week] = insights(patient)["week"]
    assert (week["metric"], week["percent"], week["days"]) == ("resting_heart_rate", 10.0, 7)


def test_the_timeline_is_in_order_and_pages_by_whole_days(patient, other):
    send(patient, unusual_last_days())
    onset = at(21).isoformat()
    for path, item in (
        ("symptoms", {"name": "Headache", "severity": 3, "onset_at": onset}),
        ("medications", {"name": "Madeupazole", "start_date": "2026-01-05"}),
        ("conditions", {"name": "Asthma", "status": "active", "diagnosed_on": "2020-02-01"}),
    ):
        assert patient.call("POST", f"/patient/{path}", json=item).status_code == 201
    whole = patient.call("GET", "/patient/timeline").json()
    days = [event["day"] for event in whole["events"]]
    assert days == sorted(days, reverse=True)
    assert {"alert", "symptom", "medication", "condition", "device"} <= {
        event["kind"] for event in whole["events"]
    }
    assert whole["earlier"] is None

    seen, before = [], None
    for _ in range(20):
        params = {"count": 1} | ({"before": before} if before else {})
        part = patient.call("GET", "/patient/timeline", params=params).json()
        seen += part["events"]
        before = part["earlier"]
        if before is None:
            break
    assert seen == whole["events"]
    only = patient.call("GET", "/patient/timeline?kind=symptom").json()["events"]
    assert [event["title"] for event in only] == ["Headache"]
    assert other.call("GET", "/patient/timeline").json()["events"] == []


def test_the_cycle_log_stays_out_of_the_timeline(patient):
    assert patient.call("GET", "/patient/timeline?kind=cycle").status_code == 422


def test_the_whole_picture_is_empty_without_readings(patient):
    found = patient.call("GET", "/patient/intelligence").json()
    assert (found["newest_day"], found["standings"], found["events"]) == (None, [], [])
    assert (found["model"]["status"], found["model"]["score"]) == ("learning", None)
    assert all(method["days_judged"] == 0 for method in found["methods"])


def test_the_whole_picture_shows_ranges_trust_and_events(patient, other):
    send(patient, unusual_last_days())
    found = patient.call("GET", "/patient/intelligence").json()
    assert found["newest_day"] == "2026-10-22"
    heart = next(s for s in found["standings"] if s["metric"] == "resting_heart_rate")
    assert heart["status"] in ("young", "established")
    assert heart["low"] < heart["median"] < heart["high"]
    assert heart["full_days"] + heart["partial_days"] + heart["missing_days"] == 28
    assert (heart["position"], heart["raises_alerts"]) == ("above", True)
    alerts = patient.call("GET", "/patient/alerts").json()
    assert {a["day"]: a["level"] for a in alerts} == {
        event["day"]: event["level"] for event in found["events"] if event["level"]
    }
    # About three weeks of data: the model is still learning and says so instead of guessing.
    assert found["model"]["status"] == "learning"
    assert found["model"]["days_learned"] < found["model"]["days_needed"]
    counts = {method["method"]: method for method in found["methods"]}
    assert counts["context_aware"]["days_flagged"] <= counts["personal_baseline"]["days_flagged"]
    assert counts["machine_learning"]["days_judged"] == 0
    assert other.call("GET", "/patient/intelligence").json()["standings"] == []
