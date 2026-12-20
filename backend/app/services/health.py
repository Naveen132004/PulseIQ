"""Dependency checks behind /ready."""

from collections.abc import Callable

import redis
import structlog
from sqlalchemy import text

from app.core.config import get_settings
from app.core.database import get_engine
from app.integrations.storage import get_storage

log = structlog.get_logger()


def check_database() -> None:
    with get_engine().connect() as connection:
        connection.execute(text("SELECT 1"))


def check_redis() -> None:
    with redis.Redis.from_url(
        get_settings().redis_url, socket_connect_timeout=3, socket_timeout=3
    ) as client:
        client.ping()


def check_storage() -> None:
    get_storage().head_bucket(Bucket=get_settings().s3_bucket)


CHECKS: dict[str, Callable[[], None]] = {
    "database": check_database,
    "redis": check_redis,
    "storage": check_storage,
}


def run_checks() -> dict[str, bool]:
    results = {}
    for name, check in CHECKS.items():
        try:
            check()
            results[name] = True
        except Exception as exc:
            log.warning("dependency_unavailable", dependency=name, error_type=type(exc).__name__)
            results[name] = False
    return results
