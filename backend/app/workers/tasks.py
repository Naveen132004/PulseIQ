from app.workers.celery_app import celery_app


@celery_app.task(name="system.ping")
def ping() -> str:
    """Proves that the API, Redis and the worker can talk to each other."""
    return "pong"
