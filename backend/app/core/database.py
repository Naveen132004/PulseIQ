"""Database engine and session handling.

Sync SQLAlchemy is used on purpose: the API and the Celery workers share the same
repositories, and FastAPI runs sync endpoints in a thread pool.
"""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from app.core.config import get_settings


@lru_cache
def get_engine() -> Engine:
    return create_engine(
        get_settings().database_url,
        pool_pre_ping=True,
        # Up to 30 of PostgreSQL's 100 connections for one process. The default of 15 is fewer
        # than the 40 requests that FastAPI's thread pool runs at once.
        pool_size=10,
        max_overflow=20,
        pool_timeout=10,
        connect_args={"connect_timeout": 3},
    )


def get_db() -> Iterator[Session]:
    """FastAPI dependency. Services commit explicitly; anything else is rolled back."""
    with Session(get_engine(), expire_on_commit=False) as session:
        yield session
