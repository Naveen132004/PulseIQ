"""The cycle log: off by default, the patient's alone, deleted when turned off."""

from datetime import timedelta

import pytest
from sqlalchemy import text

from app.core.database import get_engine
from app.main import create_app
from app.schemas.care import Scope
from app.services import lifestyle

pytestmark = pytest.mark.integration


def day(back: int) -> str:
    return (lifestyle.today() - timedelta(days=back)).isoformat()


def log(person, back: int, flow: str = "medium", **fields):
    return person.call("PUT", f"/patient/cycle/logs/{day(back)}", json={"flow": flow} | fields)


def test_it_is_off_until_the_patient_turns_it_on(patient):
    off = {"enabled": False, "enabled_at": None, "logs": [], "summary": None}
    assert patient.call("GET", "/patient/cycle").json() == off
    assert (log(patient, 1).status_code, log(patient, 1).json()["error"]["code"]) == (
        403,
        "not_enabled",
    )
    assert patient.call("DELETE", f"/patient/cycle/logs/{day(1)}").status_code == 403
    assert patient.call("PUT", "/patient/cycle", json={"accept": False}).status_code == 422
    assert patient.call("PUT", "/patient/cycle", json={"accept": True}).json()["enabled"] is True


def test_logging_counts_cycles_from_the_patients_own_entries(patient, other):
    patient.call("PUT", "/patient/cycle", json={"accept": True})
    for start in (60, 31, 3):  # three periods, 29 and 28 days apart
        for offset in range(3):
            assert log(patient, start - offset).status_code == 200
    log(patient, 45, flow="spotting")  # spotting does not start a period
    saved = log(patient, 3, flow="heavy", symptoms=["cramps", "cramps", "fatigue"], notes=" tired ")
    state = saved.json()
    assert state["logs"][2] == {
        "day": day(3),
        "flow": "heavy",
        "symptoms": ["cramps", "fatigue"],
        "notes": "tired",
    }
    assert len(state["logs"]) == 10  # saving a day again replaces it
    assert state["summary"] == {
        "last_period_start": day(3),
        "cycles_counted": 2,
        "average_cycle_days": 28,
        "shortest_cycle_days": 28,
        "longest_cycle_days": 29,
    }

    assert log(patient, -1).status_code == 422  # tomorrow
    assert log(patient, 800).status_code == 422
    assert log(patient, 2, flow="flood").status_code == 422
    assert log(patient, 2, symptoms=["made_up"]).status_code == 422
    assert patient.call("DELETE", f"/patient/cycle/logs/{day(45)}").status_code == 204
    assert patient.call("DELETE", f"/patient/cycle/logs/{day(45)}").status_code == 404

    other.call("PUT", "/patient/cycle", json={"accept": True})
    assert other.call("GET", "/patient/cycle").json()["logs"] == []
    with get_engine().connect() as db:
        stored = db.execute(text("SELECT detail FROM cycle_logs")).scalars().all()
    assert all(b"heavy" not in bytes(row) and b"cramps" not in bytes(row) for row in stored)


def test_one_cycle_is_not_enough_for_an_average(patient):
    patient.call("PUT", "/patient/cycle", json={"accept": True})
    log(patient, 30)
    summary = log(patient, 2).json()["summary"]
    assert (summary["cycles_counted"], summary["average_cycle_days"]) == (1, None)


def test_turning_it_off_deletes_everything(patient):
    patient.call("PUT", "/patient/cycle", json={"accept": True})
    log(patient, 1)
    count = text("SELECT count(*) FROM cycle_logs")
    with get_engine().connect() as db:
        before = db.execute(count).scalar()
    assert patient.call("DELETE", "/patient/cycle").status_code == 204
    assert patient.call("GET", "/patient/cycle").json()["enabled"] is False
    with get_engine().connect() as db:
        assert db.execute(count).scalar() == before - 1
    again = patient.call("PUT", "/patient/cycle", json={"accept": True}).json()
    assert again["logs"] == []


def test_nobody_else_has_a_way_to_read_it():
    """No sharing scope covers the cycle log and no other area has an endpoint for it."""
    assert not [scope for scope in Scope if "cycle" in scope.value]
    document = create_app().openapi()
    paths = document["paths"]
    mentions = [path for path in paths if "cycle" in path]
    assert mentions and all(path.startswith("/api/v1/patient/cycle") for path in mentions)
    schemas = document["components"]["schemas"]
    for name in ("SosPublic", "PatientView", "MeasurementsOut"):
        assert "cycle" not in repr(schemas.get(name, {})).lower()


def test_it_is_offered_only_to_patients_who_chose_female(new_patient):
    person = new_patient(gender="male")
    profile = person.call("GET", "/patient/profile").json()
    assert (profile["gender"], profile["cycle_available"]) == ("male", False)
    refused = person.call("PUT", "/patient/cycle", json={"accept": True})
    assert (refused.status_code, refused.json()["error"]["code"]) == (403, "not_offered")

    about = {"full_name": "Test Patient", "date_of_birth": "1999-05-04"}
    changed = person.call("PUT", "/patient/profile", json=about | {"gender": "female"}).json()
    assert changed["cycle_available"] is True
    assert person.call("PUT", "/patient/cycle", json={"accept": True}).status_code == 200
    # Changing it back never hides or deletes a log that already exists.
    changed = person.call("PUT", "/patient/profile", json=about | {"gender": "male"}).json()
    assert changed["cycle_available"] is True


def test_a_doctor_is_not_shown_gender(patient, doctor):
    from tests.integration.test_care import book

    assert book(patient, doctor).status_code == 204
    share = {"doctor_id": doctor.id, "scopes": ["profile_basic"], "days": 7}
    assert patient.call("POST", "/patient/consents", json=share).status_code == 204
    patient_id = patient.call("GET", "/patient/profile").json()["id"]
    seen = doctor.call("GET", f"/doctor/patients/{patient_id}/summary")
    assert seen.status_code == 200, seen.text
    assert "gender" not in seen.json()
