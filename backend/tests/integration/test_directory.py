"""Finding doctors and hospitals, and booking without clashes."""

from datetime import date, datetime, timedelta

import httpx
import pytest
from sqlalchemy import text

from app.core.config import get_settings
from app.core.rate_limit import get_redis
from tests.integration.conftest import Person, set_role

pytestmark = pytest.mark.integration

CHENNAI = {"latitude": 13.0827, "longitude": 80.2707}
WEEK = [{"weekday": d, "start_time": "09:00", "end_time": "10:00"} for d in range(7)]


def describe(doctor: Person, admin: Person, **change) -> Person:
    """Changes a doctor's profile and approves them again."""
    profile = doctor.call("GET", "/doctor/profile").json()
    saved = doctor.call("PUT", "/doctor/profile", json=profile | change)
    assert saved.status_code == 200, saved.text
    admin.call("POST", f"/admin/doctors/{doctor.id}/decision", json={"approve": True})
    return doctor


def search(person: Person, **filters) -> list[str]:
    response = person.call("GET", "/directory/doctors", params=filters)
    assert response.status_code == 200, response.text
    return [found["id"] for found in response.json()]


@pytest.fixture
def skin_doctor(new_doctor, admin) -> Person:
    return describe(
        new_doctor(),
        admin,
        full_name="Dr Skinner Testcase",
        specialization="Dermatology",
        city="Madurai",
        consultation_fee=400,
    )


@pytest.mark.parametrize(
    "words", ["dermatology", "Derma", "skin", "skinner", "madurai", "skin madurai", "Dr Skinner"]
)
def test_a_doctor_is_found_by_name_specialization_and_city(patient, skin_doctor, words):
    assert skin_doctor.id in search(patient, q=words)


def test_every_word_has_to_match(patient, skin_doctor):
    assert skin_doctor.id not in search(patient, q="skin chennai")
    assert skin_doctor.id not in search(patient, q="%")


def test_filters_narrow_the_list(patient, skin_doctor):
    assert skin_doctor.id in search(patient, city="MADURAI", max_fee=400, within_days=2)
    assert skin_doctor.id not in search(patient, max_fee=399)
    assert skin_doctor.id not in search(patient, city="Chennai")
    skin_doctor.call("PUT", "/doctor/availability", json={"rules": []})
    assert skin_doctor.id not in search(patient, within_days=60)
    assert skin_doctor.id in search(patient)


def test_a_doctor_is_found_by_hospital(patient, new_doctor, new_hospital, admin):
    hospital = new_hospital()
    hospital.call(
        "PUT",
        "/hospital/profile",
        json={
            "name": "Lotus Lane Clinic",
            "address": "2 Lotus Lane",
            "city": "Salem",
            "phone": "+91 44 5550 1000",
        },
    )
    doctor = describe(new_doctor(), admin, hospital_id=hospital.id)
    assert search(patient, q="lotus") == [doctor.id]
    assert doctor.id in search(patient, city="salem")
    detail = patient.call("GET", f"/directory/hospitals/{hospital.id}").json()
    assert [found["id"] for found in detail["doctor_list"]] == [doctor.id]
    assert detail["doctors"] == 1


def test_unreviewed_doctors_stay_hidden(patient, new_doctor):
    waiting = new_doctor(verified=False)
    assert waiting.id not in search(patient)
    assert patient.call("GET", f"/directory/doctors/{waiting.id}").status_code == 404


def test_the_next_free_time_skips_booked_ones(patient, skin_doctor):
    def next_free() -> str:
        return patient.call("GET", f"/directory/doctors/{skin_doctor.id}").json()["next_free"]

    first = next_free()
    booked = patient.call(
        "POST", "/patient/appointments", json={"doctor_id": skin_doctor.id, "starts_at": first}
    )
    assert booked.status_code == 204, booked.text
    assert next_free() > first


def test_sample_accounts_are_marked(patient, skin_doctor, db):
    def shown() -> bool:
        return patient.call("GET", f"/directory/doctors/{skin_doctor.id}").json()["is_sample"]

    assert shown() is False
    db.execute(text("UPDATE users SET is_sample = true WHERE email = :e"), {"e": skin_doctor.email})
    db.commit()
    assert shown() is True


def test_one_patient_cannot_be_in_two_places(patient, other, new_doctor):
    one, two = new_doctor(), new_doctor()
    day = (date.today() + timedelta(days=3)).isoformat()
    first, second = patient.call("GET", f"/directory/doctors/{one.id}/slots?day={day}").json()[:2]

    def book(person: Person, doctor: Person, at: str):
        body = {"doctor_id": doctor.id, "starts_at": at}
        return person.call("POST", "/patient/appointments", json=body)

    assert book(patient, one, first).status_code == 204
    clash = book(patient, two, first)
    assert (clash.status_code, clash.json()["error"]["code"]) == (409, "overlapping")
    assert book(other, two, first).status_code == 204
    assert book(patient, two, second).status_code == 204

    visits = patient.call("GET", "/patient/appointments").json()
    later = next(v for v in visits if v["doctor_id"] == two.id)
    earlier = next(v for v in visits if v["doctor_id"] == one.id)
    moved = patient.call(
        "POST", f"/patient/appointments/{later['id']}/reschedule", json={"starts_at": first}
    )
    assert moved.status_code == 409
    patient.call("POST", f"/patient/appointments/{earlier['id']}/cancel")
    other.call("GET", "/patient/appointments")
    assert book(patient, one, first).status_code == 204


def test_the_database_itself_refuses_two_visits_at_one_time(db):
    found = db.scalar(
        text("SELECT indexdef FROM pg_indexes WHERE indexname = 'uq_appointments_patient_time'")
    )
    assert "UNIQUE" in found
    assert "requested" in found


@pytest.fixture
def placed_hospital(new_hospital) -> Person:
    hospital = new_hospital()
    saved = hospital.call(
        "PUT",
        "/hospital/profile",
        json={
            "name": "Marina Test Hospital",
            "address": "1 Beach Road",
            "city": "Chennai",
            "phone": "+91 44 5550 1000",
            "website": "https://hospital.example",
        }
        | CHENNAI,
    )
    assert saved.status_code == 200, saved.text
    hospital.call("POST", "/hospital/departments", json={"name": "Radiology"})
    return hospital


def test_hospitals_are_found_by_word_city_and_department(patient, placed_hospital):
    def find(**filters) -> list[str]:
        found = patient.call("GET", "/directory/hospitals", params=filters).json()
        return [h["id"] for h in found]

    assert placed_hospital.id in find(q="marina")
    assert placed_hospital.id in find(q="radiology chennai")
    assert placed_hospital.id in find(city="chennai")
    assert placed_hospital.id not in find(city="Delhi")


def test_hospitals_near_a_position_come_nearest_first(patient, placed_hospital):
    near = {"latitude": 13.09, "longitude": 80.28, "radius_km": 5}
    found = patient.call("POST", "/directory/hospitals/nearby", json=near).json()
    mine = next(h for h in found if h["id"] == placed_hospital.id)
    assert mine["distance_km"] == pytest.approx(1.3, abs=0.2)
    assert [h["distance_km"] for h in found] == sorted(h["distance_km"] for h in found)
    far = {"latitude": 28.6, "longitude": 77.2, "radius_km": 50}
    assert patient.call("POST", "/directory/hospitals/nearby", json=far).json() == []


def test_a_hospital_gives_both_coordinates_and_a_real_web_address(new_hospital):
    hospital = new_hospital()
    base = hospital.call("GET", "/hospital/profile").json()
    for wrong in ({"latitude": 13.0}, {"website": "javascript:alert(1)"}):
        assert hospital.call("PUT", "/hospital/profile", json=base | wrong).status_code == 422


def test_an_unapproved_hospital_is_not_shown(patient, new_hospital):
    waiting = new_hospital(approved=False)
    assert patient.call("GET", f"/directory/hospitals/{waiting.id}").status_code == 404


def test_outside_hospitals_are_off_until_set_up(patient):
    here = CHENNAI | {"radius_km": 5}
    assert patient.call("GET", "/directory/summary").json()["outside_search"] is False
    answer = patient.call("POST", "/directory/outside", json=here)
    assert (answer.status_code, answer.json()["error"]["code"]) == (404, "not_configured")


MAP = {
    "elements": [
        {"lat": 13.10, "lon": 80.27, "tags": {"name": "Far Map Hospital", "phone": "044 1"}},
        {
            "center": {"lat": 13.083, "lon": 80.271},
            "tags": {"name": "Near Map Hospital", "website": "javascript:alert(1)"},
        },
        {"lat": 13.08, "lon": 80.27, "tags": {}},
    ]
}


def test_outside_hospitals_are_cleaned_sorted_and_kept_apart(patient, monkeypatch):
    sent: list[str] = []

    def answer(url, data, **_):
        sent.append(data["data"])
        return httpx.Response(200, json=MAP, request=httpx.Request("POST", url))

    monkeypatch.setattr(get_settings(), "places_url", "https://map.example/api")
    monkeypatch.setattr(httpx, "post", answer)
    for key in get_redis().scan_iter("places:*"):
        get_redis().delete(key)
    here = CHENNAI | {"radius_km": 7}
    found = patient.call("POST", "/directory/outside", json=here).json()
    assert [place["name"] for place in found["places"]] == ["Near Map Hospital", "Far Map Hospital"]
    assert found["places"][0]["website"] is None
    assert "OpenStreetMap" in found["credit"]
    # Only a rounded position leaves, and a second search uses the kept answer.
    assert "13.08,80.27" in sent[0]
    assert "13.0827" not in sent[0]
    patient.call("POST", "/directory/outside", json=here)
    assert len(sent) == 1
    registered = patient.call("GET", "/directory/hospitals?q=Map").json()
    assert all("Map Hospital" not in h["name"] for h in registered)


def test_a_silent_map_service_is_reported(patient, monkeypatch):
    def fail(*_, **__):
        raise httpx.ConnectTimeout("slow")

    monkeypatch.setattr(get_settings(), "places_url", "https://map.example/api")
    monkeypatch.setattr(httpx, "post", fail)
    here = {"latitude": 1.0, "longitude": 1.0, "radius_km": 3}
    answer = patient.call("POST", "/directory/outside", json=here)
    assert answer.json()["error"]["code"] == "places_unavailable"


def test_the_summary_says_how_much_there_is(patient, skin_doctor, placed_hospital):
    found = patient.call("GET", "/directory/summary").json()
    assert found["doctors"] >= 1
    assert found["hospitals"] >= 1
    assert {"Madurai", "Chennai"} <= set(found["cities"])


def test_next_free_is_a_time_that_can_be_booked(patient, skin_doctor):
    found = patient.call("GET", f"/directory/doctors/{skin_doctor.id}").json()
    day = datetime.fromisoformat(found["next_free"]) + timedelta(hours=5, minutes=30)
    path = f"/directory/doctors/{skin_doctor.id}/slots?day={day.date().isoformat()}"
    assert patient.call("GET", path).json()[0] == found["next_free"]


def test_a_doctor_who_stops_being_one_disappears(patient, skin_doctor, db):
    set_role(skin_doctor, "doctor")
    db.execute(
        text("UPDATE users SET is_active = false WHERE email = :e"), {"e": skin_doctor.email}
    )
    db.commit()
    assert skin_doctor.id not in search(patient)
