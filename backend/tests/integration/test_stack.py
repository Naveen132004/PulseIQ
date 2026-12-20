"""Runs against the real containers: python scripts/dev.py test"""

import urllib.error
import urllib.request

import pytest
from alembic.config import Config
from sqlalchemy import text

from alembic import command
from app.core.config import get_settings
from app.core.database import get_engine
from app.integrations.storage import get_storage
from app.models import RoleCode
from app.workers.tasks import ping

pytestmark = pytest.mark.integration


def test_ready_with_real_dependencies(client):
    response = client.get("/ready")
    assert response.status_code == 200, response.text
    assert response.json()["checks"] == {"database": True, "redis": True, "storage": True}


def test_extensions_and_roles_are_migrated():
    with get_engine().connect() as db:
        extensions = set(db.execute(text("SELECT extname FROM pg_extension")).scalars())
        roles = set(db.execute(text("SELECT code FROM roles")).scalars())
    assert {"vector", "citext", "btree_gist", "pg_trgm"} <= extensions
    assert roles == {role.value for role in RoleCode}


def test_models_match_migrations():
    command.check(Config("alembic.ini"))


def test_worker_processes_a_task():
    assert ping.delay().get(timeout=20) == "pong"


def test_stored_objects_are_not_public():
    storage, settings = get_storage(), get_settings()
    target = {"Bucket": settings.s3_bucket, "Key": "test/private.txt"}
    storage.put_object(**target, Body=b"x")
    url = f"{settings.s3_endpoint_url}/{target['Bucket']}/{target['Key']}"
    try:
        with pytest.raises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(url)  # noqa: S310
        assert error.value.code == 403
    finally:
        storage.delete_object(**target)
