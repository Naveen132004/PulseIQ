"""Fixed-window rate limits in Redis."""

import hashlib
from functools import lru_cache

import redis
import structlog

from app.core.config import get_settings
from app.core.errors import AppError

log = structlog.get_logger()


@lru_cache
def get_redis() -> redis.Redis:
    return redis.Redis.from_url(
        get_settings().redis_url, socket_connect_timeout=3, socket_timeout=3
    )


def limit(action: str, subject: str, maximum: int, seconds: int = 60) -> None:
    """Raises 429 above the limit. The subject is hashed so emails never reach Redis."""
    digest = hashlib.sha256(subject.encode()).hexdigest()[:32]
    key = f"rl:{get_settings().environment}:{action}:{digest}"
    try:
        with get_redis().pipeline() as pipe:
            pipe.set(key, 0, ex=seconds, nx=True)
            pipe.incr(key)
            count = int(pipe.execute()[1])
    except redis.RedisError as exc:
        # Fail closed: without this, stopping Redis would allow password guessing.
        log.error("rate_limit_unavailable", error_type=type(exc).__name__)
        raise AppError(503, "unavailable", "Please try again in a moment.") from exc
    if count > maximum:
        wait = "a minute" if seconds <= 60 else f"{seconds // 60} minutes"
        raise AppError(429, "rate_limited", f"Too many attempts. Wait {wait} and try again.")
