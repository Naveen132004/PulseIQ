"""Places from the public map, and hospitals or doctors proving that one is theirs."""

import httpx
import pytest

from app.core.config import get_settings
from app.core.rate_limit import get_redis

pytestmark = pytest.mark.integration
HERE = {"latitude": 13.0827, "longitude": 80.2707, "radius_km": 10}
PROOF = {"proof": "Call the number on our official website."}


def place(number: int, **tags) -> dict:
    return {"type": "node", "id": number, "lat": 13.08, "lon": 80.27, "tags": tags}


MAP = [
    place(1, amenity="hospital", name="Map Hospital", emergency="yes"),
    place(
        2,
        amenity="doctors",
        name="Map Heart Clinic",
        **{"healthcare:speciality": "cardiology;unknown", "website": "https://clinic.example"},
    ),
    place(3, amenity="clinic", name="Map Family Clinic"),
]


@pytest.fixture
def map_server(monkeypatch):
    def post(url, data, **_):
        asked = data["data"]
        if "node(" in asked:
            found = [p for p in MAP if f"node({p['id']})" in asked]
        else:
            wanted = ("hospital",) if '="hospital"' in asked else ("clinic", "doctors")
            found = [p for p in MAP if p["tags"]["amenity"] in wanted]
        return httpx.Response(200, json={"elements": found}, request=httpx.Request("POST", url))

    def get(url, params, **_):
        towns = [{"display_name": f"{params['q']}, India", "lat": "13.08", "lon": "80.27"}]
        return httpx.Response(200, json=towns, request=httpx.Request("GET", url))

    for key in get_redis().scan_iter("places:*"):
        get_redis().delete(key)
    monkeypatch.setattr(get_settings(), "places_url", "https://map.example/api")
    monkeypatch.setattr(get_settings(), "geocode_url", "https://towns.example/search")
    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.setattr(httpx, "get", get)
    yield
    for key in get_redis().scan_iter("places:*"):
        get_redis().delete(key)


def outside(person, **filters) -> list[dict]:
    answer = person.call("POST", "/directory/outside", json=HERE | filters)
    assert answer.status_code == 200, answer.text
    return answer.json()["places"]


def test_doctors_and_hospitals_are_found_separately(patient, map_server):
    assert [p["name"] for p in outside(patient)] == ["Map Hospital"]
    assert outside(patient)[0]["emergency"] is True
    assert {p["kind"] for p in outside(patient, kind="doctor")} == {"doctor", "clinic"}
    heart = outside(patient, kind="doctor", specialization="Cardiology")
    assert [p["name"] for p in heart] == ["Map Heart Clinic"]
    assert heart[0]["specializations"] == ["Cardiology"]
    assert [p["ref"] for p in outside(patient, kind="doctor", q="family")] == ["node/3"]


def test_a_town_is_found_without_gps(patient, map_server):
    answer = patient.call("POST", "/directory/towns", json={"name": "Chennai"})
    assert answer.json() == [{"name": "Chennai, India", "latitude": 13.08, "longitude": 80.27}]


def test_towns_are_off_until_set_up(patient):
    assert patient.call("GET", "/directory/summary").json()["town_search"] is False
    assert patient.call("POST", "/directory/towns", json={"name": "Chennai"}).status_code == 404


def test_a_claim_counts_only_after_review(patient, admin, new_hospital, map_server):
    hospital = new_hospital()
    assert hospital.call("GET", "/hospital/claim").json() is None
    made = hospital.call("POST", "/hospital/claim", json=PROOF | {"place_ref": "node/1"})
    assert (made.status_code, made.json()["status"]) == (201, "pending")
    assert made.json()["place_name"] == "Map Hospital"  # from the map, not from the browser
    again = hospital.call("POST", "/hospital/claim", json=PROOF | {"place_ref": "node/3"})
    assert again.status_code == 409
    assert outside(patient)[0]["hospital_id"] is None

    [waiting] = [c for c in admin.call("GET", "/admin/claims").json() if c["place_ref"] == "node/1"]
    assert (waiting["account_kind"], waiting["account_ready"]) == ("hospital", True)
    path = f"/admin/claims/{waiting['id']}/decision"
    assert hospital.call("POST", path, json={"approve": True}).status_code == 403
    assert admin.call("POST", path, json={"approve": True}).status_code == 204
    assert outside(patient)[0]["hospital_id"] == hospital.id
    told = hospital.call("GET", "/me/notifications").json()["items"]
    assert any("Map Hospital" in notice["text"] for notice in told)

    # Nobody else can get the same listing, and giving it back frees it.
    rival = new_hospital()
    rival.call("POST", "/hospital/claim", json=PROOF | {"place_ref": "node/1"})
    [second] = [c for c in admin.call("GET", "/admin/claims").json() if c["place_ref"] == "node/1"]
    path = f"/admin/claims/{second['id']}/decision"
    assert admin.call("POST", path, json={"approve": True}).status_code == 409
    assert hospital.call("DELETE", "/hospital/claim").status_code == 204
    assert outside(patient)[0]["hospital_id"] is None
    assert admin.call("POST", path, json={"approve": False}).status_code == 204
    assert rival.call("GET", "/hospital/claim").json()["status"] == "rejected"


def test_an_unreviewed_account_cannot_own_a_listing(admin, new_doctor, map_server):
    doctor = new_doctor(verified=False)
    doctor.call("POST", "/doctor/claim", json=PROOF | {"place_ref": "node/2"})
    [waiting] = [c for c in admin.call("GET", "/admin/claims").json() if c["place_ref"] == "node/2"]
    assert waiting["account_ready"] is False
    path = f"/admin/claims/{waiting['id']}/decision"
    answer = admin.call("POST", path, json={"approve": True}).json()
    assert answer["error"]["code"] == "account_not_reviewed"


def test_a_place_that_is_not_on_the_map_cannot_be_claimed(new_hospital, map_server):
    hospital = new_hospital()
    missing = hospital.call("POST", "/hospital/claim", json=PROOF | {"place_ref": "node/99"})
    assert missing.status_code == 404
    odd = hospital.call("POST", "/hospital/claim", json=PROOF | {"place_ref": "node(1);out;"})
    assert odd.status_code == 422
