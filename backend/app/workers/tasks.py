from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.database import get_engine
from app.services import notices
from app.workers.celery_app import celery_app


@celery_app.task(name="system.ping")
def ping() -> str:
    """Proves that the API, Redis and the worker can talk to each other."""
    return "pong"


@celery_app.task(name="notices.due")
def due_notices() -> None:
    with Session(get_engine()) as db:
        notices.send_due(db, datetime.now(UTC))
