"""Messages for whoever is logged in."""

import uuid

from fastapi import APIRouter

from app.policy.access import AnyCaller, Db
from app.schemas.notices import Notifications
from app.services import notices

router = APIRouter(prefix="/me/notifications", tags=["notifications"])


@router.get("")
def list_notifications(caller: AnyCaller, db: Db) -> Notifications:
    """The newest 50, and how many are unread in all. Kept for 90 days."""
    return notices.for_user(db, caller.user.id)


@router.post("/read", status_code=204)
def read_all(caller: AnyCaller, db: Db) -> None:
    notices.mark_read(db, caller.user.id)


@router.post("/{notification_id}/read", status_code=204)
def read_one(notification_id: uuid.UUID, caller: AnyCaller, db: Db) -> None:
    notices.mark_read(db, caller.user.id, notification_id)
