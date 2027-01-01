import os

import pytest
from fastapi.testclient import TestClient

# Tests never touch development data: they use their own database, bucket and rate limits.
os.environ["ENVIRONMENT"] = "test"
os.environ["POSTGRES_DB"] = "pulseiq_test"
os.environ["S3_BUCKET"] = "pulseiq-test"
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
