"""Celery application. Queues are described in docs/architecture/06-backend-structure.md."""

from celery import Celery
from kombu import Queue

from app.core.config import get_settings

settings = get_settings()
celery_app = Celery(
    "pulseiq",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.workers.tasks"],
)
celery_app.conf.update(
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_serializer="json",
    accept_content=["json"],
    result_expires=3600,
    timezone="UTC",
    task_default_queue="analysis",
    task_queues=[Queue(name) for name in ("critical", "analysis", "notifications", "documents")],
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "due-notices": {
            "task": "notices.due",
            "schedule": 60.0,
            # One that waited longer is dropped: the next run covers the same reminders.
            "options": {"queue": "notifications", "expires": 55},
        }
    },
)
