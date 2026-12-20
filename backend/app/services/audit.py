import uuid

from sqlalchemy.orm import Session

from app.models import AuditLog


def record(
    db: Session, action: str, actor_id: uuid.UUID | None, target_id: uuid.UUID | None = None
) -> None:
    """Adds an entry to the caller's transaction. Never pass health values."""
    db.add(AuditLog(action=action, actor_id=actor_id, target_id=target_id))
