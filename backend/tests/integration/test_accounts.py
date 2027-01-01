import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.api.v1.auth import COOKIE
from app.core.database import get_engine
from tests.integration.conftest import PASSWORD

pytestmark = pytest.mark.integration


def login(person, password=PASSWORD, email=None):
    return person.client.post(
        "/api/v1/auth/login", json={"email": email or person.email, "password": password}
    )


def refresh(person, token):
    person.client.cookies.clear()
    return person.client.post("/api/v1/auth/refresh", headers={"Cookie": f"{COOKIE}={token}"})


def test_register_then_use_the_account(patient):
    me = patient.call("GET", "/me").json()
    assert (me["email"], me["role"]) == (patient.email, "patient")


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"date_of_birth": "2015-01-01"}, "body.date_of_birth"),
        ({"password": "short"}, "body.password"),
        ({"email": "not-an-email"}, "body.email"),
        ({"accept_privacy": False}, "body.accept_privacy"),
        ({"full_name": "   "}, "body.full_name"),
        ({"gender": "unknown"}, "body.gender"),
    ],
)
def test_registration_rejects_bad_input(client, change, field):
    good = {
        "email": "new@example.com",
        "password": PASSWORD,
        "full_name": "A",
        "date_of_birth": "1999-05-04",
        "gender": "female",
        "accept_privacy": True,
    }
    response = client.post("/api/v1/auth/register/patient", json=good | change)
    assert response.status_code == 422
    assert [d["field"] for d in response.json()["error"]["details"]] == [field]


def test_email_is_unique_regardless_of_case(patient):
    body = {
        "email": patient.email.upper(),
        "password": PASSWORD,
        "full_name": "B",
        "date_of_birth": "1999-05-04",
        "gender": "female",
        "accept_privacy": True,
    }
    response = patient.client.post("/api/v1/auth/register/patient", json=body)
    assert response.status_code == 409


def test_wrong_password_and_unknown_email_look_the_same(patient):
    wrong = login(patient, password="wrong password")
    unknown = login(patient, email="nobody@example.com")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"]["message"] == unknown.json()["error"]["message"]


def test_login_is_rate_limited(patient):
    codes = [login(patient, password="wrong password").status_code for _ in range(11)]
    assert codes == [401] * 10 + [429]


def test_refresh_cookie_is_hidden_from_scripts(patient):
    cookie = login(patient).headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=strict" in cookie


def test_refresh_rotates_and_reuse_ends_the_session(patient):
    first = login(patient).cookies[COOKIE]
    response = refresh(patient, first)
    assert response.status_code == 200
    second = response.cookies[COOKIE]
    assert second != first
    patient.headers["Authorization"] = f"Bearer {response.json()['access_token']}"

    with get_engine().begin() as db:
        db.execute(text("UPDATE user_sessions SET revoked_at = revoked_at - interval '1 minute'"))
    assert refresh(patient, first).status_code == 401  # a stolen copy is replayed
    assert refresh(patient, second).status_code == 401  # so the whole session is over
    assert patient.call("GET", "/me").status_code == 401


def test_two_tabs_refreshing_together_stay_logged_in(patient):
    token = login(patient).cookies[COOKIE]
    assert [refresh(patient, token).status_code for _ in range(2)] == [200, 200]
    assert len(patient.call("GET", "/me/sessions").json()) == 2  # registration and this login


def test_a_just_used_token_is_useless_after_logout(patient):
    response = login(patient)
    token = response.cookies[COOKIE]
    patient.headers["Authorization"] = f"Bearer {response.json()['access_token']}"
    assert refresh(patient, token).status_code == 200
    patient.call("POST", "/auth/logout")
    assert refresh(patient, token).status_code == 401


def test_logout_takes_effect_immediately(patient):
    assert patient.call("POST", "/auth/logout").status_code == 204
    assert patient.call("GET", "/me").status_code == 401


def test_sessions_can_be_listed_and_ended(patient):
    login(patient)
    sessions = patient.call("GET", "/me/sessions").json()
    assert [s["current"] for s in sessions] == [False, True]
    patient.call("DELETE", f"/me/sessions/{sessions[0]['id']}")
    assert len(patient.call("GET", "/me/sessions").json()) == 1


def test_one_user_cannot_end_another_users_session(patient, other):
    target = other.call("GET", "/me/sessions").json()[0]["id"]
    patient.call("DELETE", f"/me/sessions/{target}")
    assert other.call("GET", "/me").status_code == 200


def test_disabled_account_is_locked_out(patient):
    with get_engine().begin() as db:
        db.execute(
            text("UPDATE users SET is_active = false WHERE email = :e"), {"e": patient.email}
        )
    assert patient.call("GET", "/me").status_code == 401
    assert login(patient).status_code == 401


def test_passwords_are_hashed_and_audit_log_is_append_only(patient, db):
    stored = db.scalar(
        text("SELECT password_hash FROM users WHERE email = :e"), {"e": patient.email}
    )
    assert stored.startswith("$argon2id$")
    with pytest.raises(DBAPIError, match="append-only"):
        db.execute(text("DELETE FROM audit_logs"))
