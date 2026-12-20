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
    assert settings.postgres_db == "pulseiq_test"
    admin = create_engine(
        settings.database_url.set(database="postgres"), isolation_level="AUTOCOMMIT"
    )
    with admin.connect() as db:
        db.execute(text("DROP DATABASE IF EXISTS pulseiq_test WITH (FORCE)"))
        db.execute(text("CREATE DATABASE pulseiq_test"))
    command.upgrade(Config("alembic.ini"), "head")
    ensure_bucket()
    yield
    get_engine().dispose()
    with admin.connect() as db:
        db.execute(text("DROP DATABASE pulseiq_test WITH (FORCE)"))


@pytest.fixture(autouse=True)
def clear_rate_limits():
    for key in get_redis().scan_iter("rl:test:*"):
        get_redis().delete(key)


@dataclass
class Person:
    email: str
    client: TestClient
    headers: dict[str, str] = field(default_factory=dict)

    def call(self, method: str, path: str, **kwargs):
        return self.client.request(method, f"/api/v1{path}", headers=self.headers, **kwargs)


_numbers = count(1)


@pytest.fixture
def new_patient() -> Callable[[], Person]:
    def create() -> Person:
        person = Person(f"patient{next(_numbers)}@example.com", TestClient(create_app()))
        response = person.call(
            "POST",
            "/auth/register/patient",
            json={
                "email": person.email,
                "password": PASSWORD,
                "full_name": "Test Patient",
                "date_of_birth": "1999-05-04",
                "accept_privacy": True,
            },
        )
        assert response.status_code == 201, response.text
        person.headers["Authorization"] = f"Bearer {response.json()['access_token']}"
        return person

    return create


@pytest.fixture
def patient(new_patient) -> Person:
    return new_patient()


@pytest.fixture
def other(new_patient) -> Person:
    return new_patient()


@pytest.fixture
def db():
    with get_engine().connect() as connection:
        yield connection
