"""Deleting an account, resetting a password and confirming an email address."""

import re

import pytest
from botocore.exceptions import ClientError
from sqlalchemy import text

from app.api.v1.auth import COOKIE
from app.core.config import get_settings
from app.core.database import get_engine
from app.core.rate_limit import get_redis
from app.integrations import mail
from app.integrations.storage import get_storage
from app.services import records
from tests.integration.conftest import PASSWORD, register
from tests.integration.test_accounts import login, refresh
from tests.integration.test_care import book
from tests.integration.test_patient_data import upload

pytestmark = pytest.mark.integration
NEW = "a different long password"


@pytest.fixture(autouse=True)
def empty_outbox():
    get_redis().delete("mail:test")


def delete_account(person, password=PASSWORD):
    return person.call("POST", "/me/delete", json={"password": password})


def rows(table: str) -> int:
    with get_engine().connect() as db:
        return db.scalar(text(f"SELECT count(*) FROM {table}"))  # noqa: S608


def stored(key: str) -> bool:
    try:
        get_storage().head_object(Bucket=get_settings().s3_bucket, Key=key)
    except ClientError:
        return False
    return True


def report_key(person) -> str:
    assert upload(person).status_code == 201
    with get_engine().connect() as db:
        return db.scalar(
            text(
                "SELECT storage_key FROM medical_reports r JOIN patient_profiles p "
                "ON p.id = r.patient_id JOIN users u ON u.id = p.user_id WHERE u.email = :e"
            ),
            {"e": person.email},
        )


def code_for(person, word: str = "confirm") -> str:
    """The newest code sent to this person; the word tells the two kinds apart."""
    message = next(m for m in mail.outbox() if f"To: {person.email}\n" in m and word in m)
    return re.search(r"\b(\d{6})\b", message)[1]


def wrong(code: str) -> str:
    return f"{(int(code) + 1) % 1_000_000:06d}"


def ask_reset(person) -> str:
    asked = person.client.post("/api/v1/auth/password/forgot", json={"email": person.email})
    assert asked.status_code == 204
    return code_for(person, "password")


def reset(person, code, password=NEW):
    body = {"email": person.email, "code": code, "password": password}
    return person.client.post("/api/v1/auth/password/reset", json=body)


def test_deleting_a_patient_removes_rows_files_and_access(patient, other):
    key, kept = report_key(patient), report_key(other)
    patient.call("POST", "/patient/conditions", json={"name": "Asthma"})
    refresh_token = login(patient).cookies[COOKIE]
    before = {t: rows(t) for t in ("users", "patient_profiles", "medical_conditions")}

    assert delete_account(patient, "not the password").status_code == 403
    assert stored(key)
    assert delete_account(patient).status_code == 204

    assert not stored(key)
    assert stored(kept)
    assert {t: rows(t) for t in before} == {t: n - 1 for t, n in before.items()}
    assert patient.call("GET", "/me").status_code == 401
    assert login(patient).status_code == 401
    assert refresh(patient, refresh_token).status_code == 401
    assert other.call("GET", "/me").status_code == 200


def test_if_files_cannot_be_deleted_nothing_is(patient, monkeypatch):
    key = report_key(patient)

    def broken():
        raise ConnectionError

    monkeypatch.setattr(records, "get_storage", broken)
    assert delete_account(patient).status_code == 503
    monkeypatch.undo()
    assert stored(key)
    assert len(patient.call("GET", "/patient/records").json()["items"]) == 1


def test_an_account_with_an_active_sos_is_not_deleted(patient):
    event = {"client_event_id": "7b0e7f0e-51d7-4b43-9f3f-2f0f7a3f7a11"}
    assert patient.call("POST", "/patient/sos", json=event).status_code in (200, 201)
    assert delete_account(patient).json()["error"]["code"] == "sos_active"


def test_a_doctors_notes_stay_with_the_patient(patient, doctor):
    for _ in range(2):
        assert book(patient, doctor).status_code == 204
    first, second = (a["id"] for a in patient.call("GET", "/patient/appointments").json())
    doctor.call("POST", f"/doctor/appointments/{first}/accept")
    note = {"notes": "Rest and drink water"}
    assert doctor.call("PUT", f"/doctor/appointments/{first}/consultation", json=note).is_success
    share = {"doctor_id": doctor.id, "scopes": ["symptoms"], "days": 7}
    assert patient.call("POST", "/patient/consents", json=share).status_code == 204

    assert delete_account(doctor).status_code == 204

    assert login(doctor).status_code == 401
    assert doctor.call("GET", "/me").status_code == 401
    visits = {a["id"]: a for a in patient.call("GET", "/patient/appointments").json()}
    assert {visits[first]["status"], visits[second]["status"]} == {"cancelled"}
    assert visits[first]["doctor_name"] == "Dr Sample"
    kept = patient.call("GET", f"/patient/appointments/{first}/consultation").json()
    assert kept["notes"] == note["notes"]
    assert [c["active"] for c in patient.call("GET", "/patient/consents").json()] == [False]
    assert patient.call("GET", f"/directory/doctors/{doctor.id}").status_code == 404
    with get_engine().connect() as db:
        found = db.scalar(text("SELECT count(*) FROM users WHERE email = :e"), {"e": doctor.email})
    assert found == 0


def test_an_unused_doctor_and_a_hospital_are_deleted_outright(new_doctor, new_hospital):
    before = rows("users")
    doctor, hospital = new_doctor(), new_hospital()
    assert delete_account(doctor).status_code == delete_account(hospital).status_code == 204
    # The two fixtures share one administrator, who can't be deleted this way.
    assert rows("users") - before in (0, 1)
    assert rows(f"doctor_profiles WHERE id = '{doctor.id}'") == 0


def test_an_administrator_cannot_be_deleted(admin):
    assert delete_account(admin).status_code == 409
    assert admin.call("GET", "/me").status_code == 200


def test_password_reset_works_once_and_logs_out_everywhere(patient):
    code = ask_reset(patient)
    assert rows(f"email_codes WHERE code_hash LIKE '%{code}%'") == 0  # only its hash is stored
    assert reset(patient, code, "short").status_code == 422
    assert reset(patient, code).status_code == 204
    assert reset(patient, code).json()["error"]["code"] == "bad_code"
    assert patient.call("GET", "/me").status_code == 401
    assert login(patient).status_code == 401
    assert login(patient, password=NEW).status_code == 200
    assert "password was changed" in mail.outbox()[0]


def test_a_reset_request_does_not_reveal_who_has_an_account(client, patient):
    get_redis().delete("mail:test")
    answers = [
        client.post("/api/v1/auth/password/forgot", json={"email": email})
        for email in ("nobody@example.com", patient.email)
    ]
    assert [(a.status_code, a.content) for a in answers] == [(204, b""), (204, b"")]
    assert len(mail.outbox()) == 1


def test_old_and_expired_reset_codes_fail(patient):
    first, second = ask_reset(patient), ask_reset(patient)
    if first != second:
        assert reset(patient, first).status_code == 400
    with get_engine().begin() as db:
        db.execute(text("UPDATE email_codes SET expires_at = now() - interval '1 second'"))
    assert reset(patient, second).status_code == 400
    assert login(patient).status_code == 200


def test_a_code_stops_working_after_five_wrong_tries(patient):
    code = ask_reset(patient)
    assert [reset(patient, wrong(code)).status_code for _ in range(5)] == [400] * 5
    assert reset(patient, code).status_code == 400
    assert login(patient).status_code == 200


def test_a_wrong_code_does_not_reveal_who_has_an_account(client, patient):
    ask_reset(patient)
    body = {"code": "000000", "password": NEW}
    answers = [
        client.post("/api/v1/auth/password/reset", json=body | {"email": email}).json()
        for email in ("nobody@example.com", patient.email)
    ]
    assert answers[0]["error"]["code"] == answers[1]["error"]["code"] == "bad_code"


def test_reset_requests_are_limited(client):
    codes = [
        client.post("/api/v1/auth/password/forgot", json={"email": "x@example.com"}).status_code
        for _ in range(4)
    ]
    assert codes == [204] * 3 + [429]


def test_a_new_account_works_only_after_its_code(new_patient):
    person = new_patient(confirmed=False)
    first = code_for(person)  # sent at registration
    me = person.call("GET", "/me").json()
    assert (me["signup_pending"], me["email_verified"]) == (True, False)
    for path in ("/patient/profile", "/me/notifications", "/directory/hospitals"):
        blocked = person.call("GET", path)
        assert (blocked.status_code, blocked.json()["error"]["code"]) == (
            403,
            "email_not_confirmed",
        )
    # Logging in again does not go round it.
    assert login(person).status_code == 200

    def verify(code):
        return person.call("POST", "/me/email/verify", json={"code": code}).status_code

    assert verify("12345") == 422
    assert verify(wrong(first)) == 400
    assert person.call("POST", "/me/email/verification").status_code == 204
    second = code_for(person)
    # A confirmation code can't be used to change the password.
    assert reset(person, second).status_code == 400
    assert verify(second) == 204
    me = person.call("GET", "/me").json()
    assert (me["signup_pending"], me["email_verified"]) == (False, True)
    assert person.call("GET", "/patient/profile").status_code == 200


def test_an_unconfirmed_sign_up_does_not_block_the_real_owner(new_patient, client):
    squatter = new_patient(confirmed=False)
    body = {
        "email": squatter.email,
        "password": NEW,
        "accept_privacy": True,
        "full_name": "Real Owner",
        "date_of_birth": "1990-01-01",
        "gender": "male",
    }
    again = client.post("/api/v1/auth/register/patient", json=body)
    assert again.status_code == 201
    assert squatter.call("GET", "/me").status_code == 401
    assert login(squatter).status_code == 401


def test_unconfirmed_doctors_are_not_put_forward_for_review(admin):
    about = {
        "full_name": "Dr Unconfirmed",
        "specialization": "Cardiology",
        "registration_no": "TEST/9",
        "council": "Sample Medical Council",
    }
    register("doctor", confirmed=False, **about)
    assert "Dr Unconfirmed" not in admin.call("GET", "/admin/doctors").text


@pytest.mark.parametrize(("chosen", "status"), [("patient", 200), ("doctor", 409), (None, 200)])
def test_the_chosen_kind_of_account_must_match(patient, chosen, status):
    body = {"email": patient.email, "password": PASSWORD, "role": chosen}
    answer = patient.client.post("/api/v1/auth/login", json=body)
    assert answer.status_code == status
    if status == 409:
        assert "patient account" in answer.json()["error"]["message"]
        body["password"] = "not the password"
        assert patient.client.post("/api/v1/auth/login", json=body).status_code == 401
