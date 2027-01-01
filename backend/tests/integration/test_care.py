"""Doctors, hospitals and appointments."""

from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import text

from app.core.database import get_engine

pytestmark = pytest.mark.integration

DAY = (date.today() + timedelta(days=3)).isoformat()


def slots(person, doctor):
    return person.call("GET", f"/directory/doctors/{doctor.id}/slots?day={DAY}").json()


def book(person, doctor, slot=0, **fields):
    body = {"doctor_id": doctor.id, "starts_at": slots(person, doctor)[slot]} | fields
    return person.call("POST", "/patient/appointments", json=body)


def listed(person, doctor) -> bool:
    return doctor.id in [d["id"] for d in person.call("GET", "/directory/doctors").json()]


def test_a_doctor_is_hidden_and_limited_until_verified(patient, new_doctor, admin):
    doctor = new_doctor(verified=False)
    assert not listed(patient, doctor)
    assert doctor.call("GET", "/doctor/appointments").status_code == 403
    assert doctor.call("GET", "/doctor/profile").json()["verification_status"] == "pending"
    assert doctor.id in [d["id"] for d in admin.call("GET", "/admin/doctors").json()]

    admin.call("POST", f"/admin/doctors/{doctor.id}/decision", json={"approve": True})
    assert listed(patient, doctor)
    assert doctor.call("GET", "/doctor/appointments").status_code == 200


def test_changing_registration_details_needs_a_new_review(patient, doctor):
    profile = doctor.call("GET", "/doctor/profile").json()
    assert (
        doctor.call("PUT", "/doctor/profile", json=profile | {"bio": "Hello"}).json()[
            "verification_status"
        ]
        == "verified"
    )
    changed = doctor.call("PUT", "/doctor/profile", json=profile | {"registration_no": "NEW/1"})
    assert changed.json()["verification_status"] == "pending"
    assert not listed(patient, doctor)


def test_a_hospital_waits_for_approval_and_manages_only_its_own_doctors(
    patient, new_hospital, new_doctor, admin
):
    hospital, rival = new_hospital(approved=False), new_hospital()
    assert hospital.call("GET", "/hospital/doctors").status_code == 403
    names = [h["id"] for h in patient.call("GET", "/directory/hospitals").json()]
    assert rival.id in names and hospital.id not in names

    doctor = new_doctor(verified=False)
    profile = doctor.call("GET", "/doctor/profile").json()
    join = doctor.call("PUT", "/doctor/profile", json=profile | {"hospital_id": hospital.id})
    assert join.status_code == 404  # not approved yet
    admin.call("POST", f"/admin/hospitals/{hospital.id}/decision", json={"approve": True})
    assert (
        doctor.call("PUT", "/doctor/profile", json=profile | {"hospital_id": hospital.id})
    ).status_code == 200

    decision = {"approve": True}
    assert (
        rival.call("POST", f"/hospital/doctors/{doctor.id}/decision", json=decision).status_code
        == 404
    )
    assert (
        hospital.call("POST", f"/hospital/doctors/{doctor.id}/decision", json=decision).json()[
            "verification_status"
        ]
        == "verified"
    )

    department = hospital.call("POST", "/hospital/departments", json={"name": "Cardiology"}).json()
    assert (
        hospital.call("POST", "/hospital/departments", json={"name": "Cardiology"}).status_code
        == 409
    )
    update = {"department_id": department["id"], "is_active": True}
    assert rival.call("PUT", f"/hospital/doctors/{doctor.id}", json=update).status_code == 404
    assert hospital.call("PUT", f"/hospital/doctors/{doctor.id}", json=update).status_code == 200
    card = patient.call("GET", f"/directory/doctors/{doctor.id}").json()
    assert (card["hospital_name"], card["department_name"]) == ("Sample Hospital", "Cardiology")

    update["is_active"] = False
    hospital.call("PUT", f"/hospital/doctors/{doctor.id}", json=update)
    assert not listed(patient, doctor)
    assert doctor.call("GET", "/doctor/appointments").status_code == 403


def test_a_slot_can_be_booked_once_and_is_freed_by_cancelling(patient, other, doctor):
    free = slots(patient, doctor)
    assert len(free) == 4
    assert book(patient, doctor, reason="Check-up").status_code == 204
    assert free[0] not in slots(other, doctor)
    taken = {"doctor_id": doctor.id, "starts_at": free[0]}
    assert other.call("POST", "/patient/appointments", json=taken).status_code == 409

    appointment = patient.call("GET", "/patient/appointments").json()[0]
    assert (appointment["status"], appointment["doctor_name"]) == ("requested", "Dr Sample")
    cancel = f"/patient/appointments/{appointment['id']}/cancel"
    assert other.call("POST", cancel).status_code == 404
    assert patient.call("POST", cancel).status_code == 204
    assert patient.call("POST", cancel).status_code == 409
    assert free[0] in slots(other, doctor)


@pytest.mark.parametrize(
    "starts_at", ["2020-01-01T09:00:00+05:30", f"{DAY}T09:10:00+05:30", f"{DAY}T15:00:00+05:30"]
)
def test_only_offered_slots_can_be_booked(patient, doctor, starts_at):
    body = {"doctor_id": doctor.id, "starts_at": starts_at}
    assert patient.call("POST", "/patient/appointments", json=body).status_code == 409


def test_appointment_steps_and_consultation_notes(patient, other, doctor, new_doctor):
    book(patient, doctor, reason="Chest discomfort")
    appointment = doctor.call("GET", "/doctor/appointments").json()[0]
    assert (appointment["patient_name"], appointment["reason"]) == (
        "Test Patient",
        "Chest discomfort",
    )
    base = f"/doctor/appointments/{appointment['id']}"
    notes = {"notes": "Advised rest.", "prescription": "Sample tablet", "follow_up_on": DAY}

    assert new_doctor().call("POST", f"{base}/accept").status_code == 404
    assert doctor.call("PUT", f"{base}/consultation", json=notes).status_code == 409
    assert doctor.call("POST", f"{base}/accept").status_code == 204
    assert doctor.call("POST", f"{base}/accept").status_code == 409
    assert doctor.call("POST", f"{base}/complete").status_code == 409  # not started yet
    with get_engine().begin() as db:
        db.execute(
            text("UPDATE appointments SET starts_at = now() - interval '1 hour' WHERE id = :id"),
            {"id": appointment["id"]},
        )
    assert doctor.call("POST", f"{base}/complete").status_code == 204

    mine = f"/patient/appointments/{appointment['id']}/consultation"
    assert patient.call("GET", mine).status_code == 404
    assert doctor.call("PUT", f"{base}/consultation", json=notes).status_code == 200
    assert patient.call("GET", mine).json()["notes"] == "Advised rest."
    assert patient.call("GET", mine).json()["prescription"] == "Sample tablet"
    assert other.call("GET", mine).status_code == 404
    with get_engine().connect() as db:
        stored = db.scalar(text("SELECT notes FROM consultations"))
    assert b"Advised" not in bytes(stored)


def test_hospital_sees_scheduling_facts_only(patient, new_hospital, doctor):
    hospital = new_hospital()
    profile = doctor.call("GET", "/doctor/profile").json()
    doctor.call("PUT", "/doctor/profile", json=profile | {"hospital_id": hospital.id})
    hospital.call("POST", f"/hospital/doctors/{doctor.id}/decision", json={"approve": True})
    book(patient, doctor, reason="Private reason")

    rows = hospital.call("GET", "/hospital/appointments").json()
    assert set(rows[0]) == {"id", "starts_at", "status", "doctor_name"}
    summary = hospital.call("GET", "/hospital/summary").json()
    assert (summary["doctors"], summary["appointments"]) == (1, {"requested": 1})
    assert "Private" not in hospital.call("GET", "/hospital/appointments").text


def test_rescheduling_moves_the_slot_and_asks_the_doctor_again(patient, other, doctor):
    first, second, third, _ = slots(patient, doctor)
    book(patient, doctor)
    book(other, doctor)  # the first time is gone, so this takes the second
    mine = patient.call("GET", "/patient/appointments").json()[0]
    doctor.call("POST", f"/doctor/appointments/{mine['id']}/accept")
    url = f"/patient/appointments/{mine['id']}/reschedule"

    assert other.call("POST", url, json={"starts_at": third}).status_code == 404
    assert patient.call("POST", url, json={"starts_at": second}).status_code == 409
    assert patient.call("POST", url, json={"starts_at": third}).status_code == 204
    moved = patient.call("GET", "/patient/appointments").json()[0]
    assert moved["status"] == "requested"  # the doctor has to accept the new time
    assert datetime.fromisoformat(moved["starts_at"]) == datetime.fromisoformat(third)
    assert slots(other, doctor)[0] == first

    patient.call("POST", f"/patient/appointments/{mine['id']}/cancel")
    assert patient.call("POST", url, json={"starts_at": first}).status_code == 409
