import os

import pytest
from fastapi.testclient import TestClient

# Unit tests need settings but no running services. Real values, when present, win.
for key, value in {
    "ENVIRONMENT": "test",
    "POSTGRES_USER": "unit",
    "POSTGRES_PASSWORD": "unit",
    "POSTGRES_DB": "unit",
    "REDIS_PASSWORD": "unit",
    "S3_ENDPOINT_URL": "http://localhost:1",
    "S3_ACCESS_KEY": "unit",
    "S3_SECRET_KEY": "unit",
}.items():
    os.environ.setdefault(key, value)

from app.main import create_app  # noqa: E402 - settings must exist first


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(), raise_server_exceptions=False)
