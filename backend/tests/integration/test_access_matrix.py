"""Every endpoint is checked from the OpenAPI document, so a new one can't be forgotten."""

import uuid

import pytest
from sqlalchemy import text

from app.core.database import get_engine
from app.main import create_app

pytestmark = pytest.mark.integration

PUBLIC = {
    ("POST", "/api/v1/auth/register/patient"),
    ("POST", "/api/v1/auth/login"),
    ("POST", "/api/v1/auth/refresh"),
}
ENDPOINTS = [
    (method.upper(), path)
    for path, methods in create_app().openapi()["paths"].items()
    for method in methods
    if path.startswith("/api/v1")
]
PATIENT_ONLY = [(m, p) for m, p in ENDPOINTS if p.startswith("/api/v1/patient")]


def fill(path: str) -> str:
    for name in ("item_id", "report_id", "session_id"):
        path = path.replace(f"{{{name}}}", str(uuid.uuid4()))
    assert "{" not in path
    return path


@pytest.mark.parametrize(("method", "path"), [e for e in ENDPOINTS if e not in PUBLIC])
def test_login_is_required(client, method, path):
    assert client.request(method, fill(path)).status_code == 401
    bad = {"Authorization": "Bearer not.a.token"}
    assert client.request(method, fill(path), headers=bad).status_code == 401


@pytest.mark.parametrize("role", ["doctor", "hospital_admin", "platform_admin"])
def test_other_roles_cannot_use_patient_endpoints(patient, role):
    with get_engine().begin() as db:
        db.execute(
            text("UPDATE users SET role = :r WHERE email = :e"),
            {"r": role, "e": patient.email},
        )
    assert len(PATIENT_ONLY) > 20
    for method, path in PATIENT_ONLY:
        response = patient.call(method, fill(path).removeprefix("/api/v1"))
        assert response.status_code == 403, (method, path)
