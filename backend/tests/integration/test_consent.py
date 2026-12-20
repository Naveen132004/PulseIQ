"""A doctor reads a patient's data only with a live consent for that exact category."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.database import get_engine
from tests.integration.test_care import book
from tests.integration.test_patient_data import ENTRIES, PDF, upload

pytestmark = pytest.mark.integration

VIEWS = {
    "summary": "profile_basic",
    "history": "conditions_history",
    "medications": "allergies_medications",
    "symptoms": "symptoms",
    "records": "reports_selected",
    "measurements": "measurements",
}


@pytest.fixture
def patient_id(patient, doctor) -> str:
    """A patient with data in every category and an appointment with the doctor."""
    for kind, entry in ENTRIES.items():
        assert patient.call("POST", f"/patient/{kind}", json=entry).status_code == 201
    assert book(patient, doctor).status_code == 204
    return doctor.call("GET", "/doctor/appointments").json()[0]["patient_id"]


def grant(patient, doctor, scopes, **fields):
    body = {"doctor_id": doctor.id, "scopes": scopes} | fields
    return patient.call("POST", "/patient/consents", json=body)


def codes(doctor, patient_id) -> dict[str, int]:
    return {
        view: doctor.call("GET", f"/doctor/patients/{patient_id}/{view}").status_code
        for view in VIEWS
    }


def test_booking_an_appointment_shares_nothing(doctor, patient_id):
    assert set(codes(doctor, patient_id).values()) == {403}
    access = doctor.call("GET", f"/doctor/patients/{patient_id}").json()
    assert (access["full_name"], access["scopes"]) == ("Test Patient", [])
    assert doctor.call("GET", "/doctor/patients").json() == []


@pytest.mark.parametrize("view", [v for v in VIEWS if v != "records"])
def test_each_category_is_opened_only_by_its_own_scope(patient, doctor, patient_id, view):
    assert grant(patient, doctor, [VIEWS[view]]).status_code == 204
    expected = {v: 200 if v == view else 403 for v in VIEWS}
    assert codes(doctor, patient_id) == expected


def test_shared_data_matches_what_the_patient_entered(patient, doctor, patient_id):
    grant(patient, doctor, ["allergies_medications", "conditions_history"])
    shared = doctor.call("GET", f"/doctor/patients/{patient_id}/medications").json()
    assert shared["allergies"][0]["substance"] == "Peanuts"
    assert shared["medications"][0]["name"] == "Salbutamol"
    history = doctor.call("GET", f"/doctor/patients/{patient_id}/history").json()
    assert history["conditions"][0]["notes"] == "since childhood"


def test_revoking_and_expiry_end_access_at_once(patient, doctor, patient_id):
    grant(patient, doctor, ["symptoms"])
    url = f"/doctor/patients/{patient_id}/symptoms"
    assert doctor.call("GET", url).status_code == 200
    consent = patient.call("GET", "/patient/consents").json()[0]
    assert consent["active"] and consent["doctor_name"] == "Dr Sample"

    assert patient.call("DELETE", f"/patient/consents/{consent['id']}").status_code == 204
    assert doctor.call("GET", url).status_code == 403
    assert patient.call("DELETE", f"/patient/consents/{consent['id']}").status_code == 404

    grant(patient, doctor, ["symptoms"], days=1)
    assert doctor.call("GET", url).status_code == 200
    with get_engine().begin() as db:
        db.execute(text("UPDATE consents SET expires_at = now() - interval '1 minute'"))
    assert doctor.call("GET", url).status_code == 403
    assert [c["active"] for c in patient.call("GET", "/patient/consents").json()] == [False, False]


def test_a_new_consent_replaces_the_old_one(patient, doctor, patient_id):
    grant(patient, doctor, ["symptoms", "profile_basic"])
    grant(patient, doctor, ["profile_basic"])
    assert codes(doctor, patient_id)["symptoms"] == 403
    assert [c["active"] for c in patient.call("GET", "/patient/consents").json()] == [True, False]


def test_consent_is_for_one_doctor_and_one_patient(patient, other, doctor, new_doctor, patient_id):
    grant(patient, doctor, list(VIEWS.values())[:4])
    assert set(codes(new_doctor(), patient_id).values()) == {403}
    book(other, doctor, slot=1)
    stranger = next(
        a["patient_id"]
        for a in doctor.call("GET", "/doctor/appointments").json()
        if a["patient_id"] != patient_id
    )
    assert set(codes(doctor, stranger).values()) == {403}


def test_only_chosen_reports_are_shared(patient, other, doctor, patient_id):
    chosen = upload(patient, title="Shared").json()["id"]
    private = upload(patient, title="Private").json()["id"]
    foreign = upload(other).json()["id"]
    reports = ["reports_selected"]
    assert grant(patient, doctor, reports).status_code == 422
    assert grant(patient, doctor, ["symptoms"], report_ids=[chosen]).status_code == 422
    assert grant(patient, doctor, reports, report_ids=[foreign]).status_code == 404
    assert grant(patient, doctor, reports, report_ids=[chosen]).status_code == 204

    base = f"/doctor/patients/{patient_id}/records"
    assert [r["title"] for r in doctor.call("GET", base).json()] == ["Shared"]
    assert doctor.call("GET", f"{base}/{chosen}/content").content == PDF
    assert doctor.call("GET", f"{base}/{private}/content").status_code == 403
    assert doctor.call("GET", f"{base}/{foreign}/content").status_code == 403

    patient.call("DELETE", f"/patient/records/{chosen}")
    assert doctor.call("GET", base).json() == []


def test_every_read_is_logged_for_the_patient(patient, other, doctor, patient_id, db):
    grant(patient, doctor, ["symptoms"])
    doctor.call("GET", f"/doctor/patients/{patient_id}/symptoms")
    doctor.call("GET", f"/doctor/patients/{patient_id}/history")  # refused, so not logged
    history = patient.call("GET", "/patient/access-history").json()
    assert [(h["doctor_name"], h["data_category"]) for h in history] == [("Dr Sample", "symptoms")]
    assert other.call("GET", "/patient/access-history").json() == []
    with pytest.raises(DBAPIError, match="append-only"):
        db.execute(text("DELETE FROM access_logs"))


def test_a_doctor_can_ask_and_the_patient_decides(patient, doctor, new_doctor, patient_id):
    ask = {"scopes": ["symptoms"], "message": "For your visit"}
    url = f"/doctor/patients/{patient_id}/consent-requests"
    assert new_doctor().call("POST", url, json=ask).status_code == 403  # no appointment
    assert doctor.call("POST", url, json=ask).status_code == 204
    assert doctor.call("POST", url, json=ask).status_code == 204  # replaces the first
    assert doctor.call("GET", f"/doctor/patients/{patient_id}").json()["pending_request"]

    [request] = patient.call("GET", "/patient/consent-requests").json()
    assert (request["doctor_name"], request["scopes"]) == ("Dr Sample", ["symptoms"])
    decline = f"/patient/consent-requests/{request['id']}/decline"
    assert patient.call("POST", decline).status_code == 204
    assert patient.call("POST", decline).status_code == 404
    assert codes(doctor, patient_id)["symptoms"] == 403

    doctor.call("POST", url, json=ask)
    grant(patient, doctor, ["symptoms"])
    assert patient.call("GET", "/patient/consent-requests").json() == []
    assert codes(doctor, patient_id)["symptoms"] == 200


def test_consent_cannot_be_given_to_an_unverified_doctor(patient, new_doctor):
    assert grant(patient, new_doctor(verified=False), ["symptoms"]).status_code == 404
