"""Messages inside PulseIQ, and reminders set by the patient."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import get_engine
from app.services import notices
from app.services.directory import IST
from tests.health_export import at, export, record
from tests.integration.test_account_care import delete_account
from tests.integration.test_care import book, slots

pytestmark = pytest.mark.integration


def inbox(person) -> list[str]:
    return [n["text"] for n in person.call("GET", "/me/notifications").json()["items"]]


def run(now: datetime) -> None:
    with Session(get_engine()) as db:
        notices.send_due(db, now)


def first_visit(person) -> dict:
    return person.call("GET", "/patient/appointments").json()[0]


def test_each_side_hears_about_an_appointment(patient, doctor, other):
    before = len(inbox(doctor))
    book(patient, doctor)
    visit = first_visit(patient)
    doctor.call("POST", f"/doctor/appointments/{visit['id']}/accept")
    assert inbox(doctor)[0].startswith("A patient asked for an appointment on")
    assert "Test Patient" not in " ".join(inbox(doctor))
    assert inbox(patient)[0].startswith("Dr Sample accepted your appointment on")

    later = {"starts_at": slots(patient, doctor)[1]}
    moved = patient.call("POST", f"/patient/appointments/{visit['id']}/reschedule", json=later)
    assert moved.status_code == 204
    assert "asked to move" in inbox(doctor)[0]
    patient.call("POST", f"/patient/appointments/{visit['id']}/cancel")
    assert "cancelled" in inbox(doctor)[0]
    assert len(inbox(doctor)) == before + 3
    assert inbox(other) == []


def test_a_refused_booking_tells_nobody(patient, other, doctor):
    slot = slots(patient, doctor)[0]
    book(patient, doctor)
    before = inbox(doctor)
    body = {"doctor_id": doctor.id, "starts_at": slot}
    assert other.call("POST", "/patient/appointments", json=body).status_code == 409
    assert inbox(doctor) == before


def test_messages_can_be_read_only_by_their_owner(patient, other, doctor):
    book(patient, doctor)
    visit = first_visit(patient)["id"]
    doctor.call("POST", f"/doctor/appointments/{visit}/accept")
    doctor.call("PUT", f"/doctor/appointments/{visit}/consultation", json={"notes": "Rest"})
    doctor.call("PUT", f"/doctor/appointments/{visit}/consultation", json={"notes": "Rest more"})
    mine = patient.call("GET", "/me/notifications").json()
    assert mine["unread"] == 2  # corrected notes are not announced twice
    assert "Rest" not in " ".join(inbox(patient))

    one = mine["items"][0]["id"]
    other.call("POST", f"/me/notifications/{one}/read")
    other.call("POST", "/me/notifications/read")
    assert patient.call("GET", "/me/notifications").json()["unread"] == 2
    patient.call("POST", f"/me/notifications/{one}/read")
    assert patient.call("GET", "/me/notifications").json()["unread"] == 1
    patient.call("POST", "/me/notifications/read")
    assert patient.call("GET", "/me/notifications").json()["unread"] == 0


def test_text_is_encrypted_in_the_database(patient, doctor, db):
    book(patient, doctor)
    stored = db.scalars(text("SELECT text FROM notifications")).all()
    assert stored
    assert not any(b"patient" in bytes(row) for row in stored)


def test_a_new_alert_is_announced_once_without_its_numbers(patient):
    values = [60, 61, 59, 60, 62, 60, 61, 59, 60, 61, 60, 59, 60, 61, 60, 90, 91]
    rows = [record("RestingHeartRate", at(day), value) for day, value in enumerate(values)]
    for _ in range(2):
        sent = patient.call(
            "POST", "/patient/health/imports", files={"file": ("export.xml", export(*rows))}
        )
        assert sent.status_code == 201
    assert patient.call("GET", "/patient/alerts").json()
    assert len(inbox(patient)) == 1
    assert not any(character.isdigit() for character in inbox(patient)[0])


REMINDER = {"label": "Evening walk", "at_time": "18:30", "days": list(range(7))}


def test_a_reminder_fires_once_at_its_time(patient, other):
    created = patient.call("POST", "/patient/reminders", json=REMINDER)
    assert created.status_code == 201, created.text
    tomorrow = datetime.now(IST).date() + timedelta(days=1)
    due = datetime.combine(tomorrow, datetime.min.time(), IST) + timedelta(hours=18, minutes=30)

    run(due - timedelta(minutes=1))
    assert inbox(patient) == []
    run(due + timedelta(seconds=20))
    run(due + timedelta(minutes=5))
    assert inbox(patient) == ["Evening walk"]
    run(due + timedelta(days=1, hours=2))  # the scheduler was off: too late to be useful
    assert inbox(patient) == ["Evening walk"]

    path = f"/patient/reminders/{created.json()['id']}"
    assert other.call("DELETE", path).status_code == 404
    assert patient.call("PUT", path, json=REMINDER | {"active": False}).status_code == 200
    run(due + timedelta(days=2))
    assert inbox(patient) == ["Evening walk"]


def test_a_reminder_keeps_to_its_days_and_crosses_midnight(patient):
    today = datetime.now(IST).date()
    day = today + timedelta(days=3)
    late = REMINDER | {"at_time": "23:59", "days": [day.weekday()]}
    assert patient.call("POST", "/patient/reminders", json=late).status_code == 201
    midnight = datetime.combine(day + timedelta(days=1), datetime.min.time(), IST)
    run(midnight - timedelta(days=1, seconds=-1))  # the end of the day before
    assert inbox(patient) == []
    run(midnight + timedelta(seconds=30))
    assert inbox(patient) == ["Evening walk"]


def test_a_reminder_set_after_its_time_waits_for_the_next_day(patient):
    now = datetime.now(IST)
    just_now = REMINDER | {"at_time": f"{now:%H:%M}"}
    patient.call("POST", "/patient/reminders", json=just_now)
    run(now + timedelta(minutes=1))
    assert inbox(patient) == []


@pytest.mark.parametrize(
    "change", [{"days": []}, {"days": [7]}, {"at_time": "25:00"}, {"at_time": "9:30:15"},
               {"label": " "}]
)  # fmt: skip
def test_reminder_input_is_checked(patient, change):
    assert patient.call("POST", "/patient/reminders", json=REMINDER | change).status_code == 422


def test_an_accepted_visit_is_announced_the_day_before(patient, doctor):
    book(patient, doctor)
    visit = first_visit(patient)
    starts = datetime.fromisoformat(visit["starts_at"])
    run(starts - timedelta(hours=20))
    assert not any("Coming up" in line for line in inbox(patient))  # not accepted yet
    doctor.call("POST", f"/doctor/appointments/{visit['id']}/accept")
    for hours in (25, 20, 1):
        run(starts - timedelta(hours=hours))
    assert sum("Coming up" in line for line in inbox(patient)) == 1


def test_a_suggested_follow_up_is_announced_on_its_day(patient, doctor):
    book(patient, doctor)
    visit = first_visit(patient)["id"]
    doctor.call("POST", f"/doctor/appointments/{visit}/accept")
    day = datetime.now(IST).date() + timedelta(days=30)
    note = {"notes": "Come back", "follow_up_on": str(day)}
    doctor.call("PUT", f"/doctor/appointments/{visit}/consultation", json=note)
    noon = datetime.combine(day, datetime.min.time(), IST) + timedelta(hours=12)
    run(noon - timedelta(days=1))
    run(noon)
    run(noon + timedelta(hours=1))
    assert sum("follow-up" in line for line in inbox(patient)) == 1


def test_old_messages_are_removed(patient, doctor):
    book(patient, doctor)
    first_visit(patient)
    assert inbox(doctor)
    with get_engine().begin() as db:
        db.execute(text("UPDATE notifications SET created_at = now() - interval '91 days'"))
    run(datetime.now(UTC))
    assert inbox(doctor) == []


def test_the_other_side_is_told_when_an_account_is_deleted(patient, other, new_doctor):
    leaving, staying = new_doctor(), new_doctor()
    book(patient, leaving)
    book(other, staying)
    assert delete_account(leaving).status_code == 204
    assert "left PulseIQ" in inbox(patient)[0]
    assert delete_account(other).status_code == 204
    assert "cancelled" in inbox(staying)[0]
