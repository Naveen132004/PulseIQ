import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.logging import redact
from app.main import create_app
from app.services import health


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_ready_reports_which_dependency_failed(client, monkeypatch):
    def broken() -> None:
        raise ConnectionError

    monkeypatch.setattr(health, "CHECKS", {"database": lambda: None, "redis": broken})
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "checks": {"database": True, "redis": False}}


def test_request_id_is_kept_when_valid_and_replaced_when_not(client):
    kept = client.get("/health", headers={"X-Request-ID": "abc-12345"})
    assert kept.headers["X-Request-ID"] == "abc-12345"
    replaced = client.get("/health", headers={"X-Request-ID": "bad id; injected"})
    assert replaced.headers["X-Request-ID"] != "bad id; injected"


def test_unknown_route_uses_error_envelope(client):
    response = client.get("/nope")
    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "not_found"
    assert error["request_id"] == response.headers["X-Request-ID"]


class Body(BaseModel):
    pulse: int


@pytest.fixture
def error_client():
    app = create_app()

    @app.post("/validate")
    def validate(body: Body) -> None: ...

    @app.get("/conflict")
    def conflict() -> None:
        raise AppError(409, "slot_taken", "That slot was just booked.")

    @app.get("/crash")
    def crash() -> None:
        raise RuntimeError("secret detail")

    return TestClient(app, raise_server_exceptions=False)


def test_validation_error_does_not_echo_submitted_values(error_client):
    response = error_client.post("/validate", json={"pulse": "my-private-value"})
    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "body.pulse"
    assert "my-private-value" not in response.text


def test_app_error_envelope(error_client):
    response = error_client.get("/conflict")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "slot_taken"


def test_unexpected_error_hides_details(error_client):
    response = error_client.get("/crash")
    assert response.status_code == 500
    assert "secret detail" not in response.text
    assert response.json()["error"]["request_id"]


def test_log_redaction():
    event = redact(None, "info", {"event": "x", "Password": "p", "value": 98})
    assert event == {"event": "x", "Password": "[redacted]", "value": "[redacted]"}


def test_docs_are_disabled_in_production(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    get_settings.cache_clear()
    try:
        assert TestClient(create_app()).get("/docs").status_code == 404
    finally:
        get_settings.cache_clear()
