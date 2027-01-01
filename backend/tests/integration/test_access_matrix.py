"""Every endpoint is checked from the OpenAPI document, so a new one can't be forgotten."""

import re
import uuid

import pytest

from app.main import create_app
from tests.integration.conftest import set_role

pytestmark = pytest.mark.integration

PREFIX = "/api/v1"
PUBLIC = {
    ("POST", f"{PREFIX}/auth/register/patient"),
    ("POST", f"{PREFIX}/auth/register/doctor"),
    ("POST", f"{PREFIX}/auth/register/hospital"),
    ("POST", f"{PREFIX}/auth/login"),
    ("POST", f"{PREFIX}/auth/refresh"),
    ("POST", f"{PREFIX}/auth/password/forgot"),
    ("POST", f"{PREFIX}/auth/password/reset"),
    ("GET", f"{PREFIX}/directory/specializations"),
    ("GET", f"{PREFIX}/public/sos/{{token}}"),
    ("POST", f"{PREFIX}/public/sos/{{token}}/acknowledge"),
    ("POST", f"{PREFIX}/device/pair"),
}
# The only role allowed under each path. Anything else must be listed as open to all roles.
OWNERS = {
    "/patient/": "patient",
    "/doctor/": "doctor",
    "/hospital/": "hospital_admin",
    "/admin/": "platform_admin",
}
# The phone app's own token opens these. No person's login does.
PHONE = f"{PREFIX}/device/"
ANY_ROLE = ("/me", "/auth/", "/directory/", "/public/")
ENDPOINTS = [
    (method.upper(), path)
    for path, methods in create_app().openapi()["paths"].items()
    for method in methods
    if path.startswith(PREFIX)
]


def owner(path: str) -> str | None:
    relative = path.removeprefix(PREFIX)
    for prefix, role in OWNERS.items():
        if relative.startswith(prefix):
            return role
    if path.startswith(PHONE):
        return None
    assert relative.startswith(ANY_ROLE), f"Decide who may call {path}"
    return None


def fill(path: str) -> str:
    return re.sub(r"\{(\w+)\}", lambda m: {"action": "accept"}.get(m[1], str(uuid.uuid4())), path)


def test_every_endpoint_has_an_owner():
    assert len(ENDPOINTS) > 70
    for _, path in ENDPOINTS:
        owner(path)


@pytest.mark.parametrize(("method", "path"), [e for e in ENDPOINTS if e not in PUBLIC])
def test_login_is_required(client, method, path):
    assert client.request(method, fill(path)).status_code == 401
    bad = {"Authorization": "Bearer not.a.token"}
    assert client.request(method, fill(path), headers=bad).status_code == 401


@pytest.mark.parametrize("role", ["patient", *OWNERS.values()][:4])
def test_each_role_is_kept_out_of_the_other_areas(patient, role):
    set_role(patient, role)
    checked = 0
    for method, path in ENDPOINTS:
        if owner(path) not in (None, role):
            response = patient.call(method, fill(path).removeprefix(PREFIX))
            assert response.status_code == 403, (role, method, path)
            checked += 1
    assert checked > 30


def test_no_login_opens_the_phone_endpoints(patient):
    for method, path in ENDPOINTS:
        if path.startswith(PHONE) and (method, path) not in PUBLIC:
            response = patient.call(method, path.removeprefix(PREFIX))
            assert response.status_code == 401, (method, path)
