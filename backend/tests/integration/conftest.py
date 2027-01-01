from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import count

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from alembic import command
from app.core.config import get_settings
from app.core.database import get_engine
from app.core.rate_limit import get_redis
from app.integrations.storage import ensure_bucket
from app.main import create_app

PASSWORD = "correct horse battery"


@pytest.fixture(scope="session", autouse=True)
def test_database():
    """A fresh database built by the real migrations."""
    settings = get_settings()
    name = settings.postgres_db
    assert name.startswith("pulseiq_test_")
    admin = create_engine(
        settings.database_url.set(database="postgres"), isolation_level="AUTOCOMMIT"
    )
    with admin.connect() as db:
        db.execute(text(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)"))
        db.execute(text(f"CREATE DATABASE {name}"))
    command.upgrade(Config("alembic.ini"), "head")
    ensure_bucket()
    yield
    get_engine().dispose()
    with admin.connect() as db:
        db.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))


@pytest.fixture(autouse=True)
def clear_rate_limits():
    for key in get_redis().scan_iter("rl:test:*"):
        get_redis().delete(key)


@dataclass
class Person:
    email: str
    client: TestClient
    headers: dict[str, str] = field(default_factory=dict)
    id: str = ""  # the doctor or hospital ID, where there is one

    def call(self, method: str, path: str, **kwargs):
        return self.client.request(method, f"/api/v1{path}", headers=self.headers, **kwargs)


_numbers = count(1)


def register(kind: str, confirmed: bool = True, **fields) -> Person:
    person = Person(f"{kind}{next(_numbers)}@example.com", TestClient(create_app()))
    body = {"email": person.email, "password": PASSWORD, "accept_privacy": True} | fields
    response = person.call("POST", f"/auth/register/{kind}", json=body)
    assert response.status_code == 201, response.text
    person.headers["Authorization"] = f"Bearer {response.json()['access_token']}"
    if confirmed:
        with get_engine().begin() as db:
            db.execute(
                text(
                    "UPDATE users SET signup_pending = false, email_verified_at = now() "
                    "WHERE email = :e"
                ),
                {"e": person.email},
            )
    return person


def set_role(person: Person, role: str) -> None:
    with get_engine().begin() as db:
        db.execute(
            text("UPDATE users SET role = :r WHERE email = :e"), {"r": role, "e": person.email}
        )


@pytest.fixture
def new_patient() -> Callable[..., Person]:
    about = {"full_name": "Test Patient", "date_of_birth": "1999-05-04", "gender": "female"}
    return lambda **change: register("patient", **about | change)


@pytest.fixture
def patient(new_patient) -> Person:
    return new_patient()


@pytest.fixture
def other(new_patient) -> Person:
    return new_patient()


@pytest.fixture
def admin(new_patient) -> Person:
    person = new_patient()
    set_role(person, "platform_admin")
    return person


@pytest.fixture
def new_hospital(admin) -> Callable[..., Person]:
    def create(approved: bool = True) -> Person:
        person = register(
            "hospital",
            hospital_name="Sample Hospital",
            address="1 Example Road",
            city="Chennai",
            phone="+91 44 5550 1000",
        )
        person.id = person.call("GET", "/hospital/profile").json()["id"]
        if approved:
            decision = admin.call(
                "POST", f"/admin/hospitals/{person.id}/decision", json={"approve": True}
            )
            assert decision.status_code == 200, decision.text
        return person

    return create


WEEK = [{"weekday": d, "start_time": "09:00", "end_time": "11:00"} for d in range(7)]


@pytest.fixture
def new_doctor(admin) -> Callable[..., Person]:
    def create(verified: bool = True) -> Person:
        person = register(
            "doctor",
            full_name="Dr Sample",
            specialization="Cardiology",
            registration_no="TEST/12345",
            council="Sample Medical Council",
        )
        person.id = person.call("GET", "/doctor/profile").json()["id"]
        if verified:
            decision = admin.call(
                "POST", f"/admin/doctors/{person.id}/decision", json={"approve": True}
            )
            assert decision.status_code == 200, decision.text
            hours = person.call("PUT", "/doctor/availability", json={"rules": WEEK})
            assert hours.status_code == 200, hours.text
        return person

    return create


@pytest.fixture
def doctor(new_doctor) -> Person:
    return new_doctor()


@pytest.fixture
def db():
    with get_engine().connect() as connection:
        yield connection
