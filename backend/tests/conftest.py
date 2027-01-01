import os

import pytest
from fastapi.testclient import TestClient

# Tests never touch development data: they use their own database, bucket and rate limits.
os.environ["ENVIRONMENT"] = "test"
# Parts of the suite can run side by side, each in its own slot: TEST_SLOT=1, 2 and so on.
# The background worker listens to slot 0, so test_stack.py belongs there.
SLOT = os.environ.get("TEST_SLOT", "0")
os.environ["POSTGRES_DB"] = f"pulseiq_test_{SLOT}"
os.environ["S3_BUCKET"] = f"pulseiq-test-{SLOT}"
os.environ["REDIS_DB"] = SLOT
os.environ["PLACES_URL"] = os.environ["GEOCODE_URL"] = ""
os.environ["GEMINI_API_KEY"] = ""
os.environ["SMTP_HOST"] = ""  # nor send real email
os.environ["ANTHROPIC_API_KEY"] = ""  # tests never call the real AI service

# Unit tests need settings but no running services. Real values, when present, win.
for key, value in {
    "POSTGRES_USER": "unit",
    "POSTGRES_PASSWORD": "unit",
    "REDIS_PASSWORD": "unit",
    "JWT_SECRET": "unit-test-secret-unit-test-secret-1",
    "FIELD_ENCRYPTION_SECRET": "unit-test-secret-unit-test-secret-2",
    "S3_ENDPOINT_URL": "http://localhost:1",
    "S3_ACCESS_KEY": "unit",
    "S3_SECRET_KEY": "unit",
}.items():
    os.environ.setdefault(key, value)

from app.main import create_app  # noqa: E402 - settings must exist first


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(), raise_server_exceptions=False)
