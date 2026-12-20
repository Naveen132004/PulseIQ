"""Queries for rows that belong to one patient. Every function requires the patient's ID."""

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import PatientOwned


def list_owned[T: PatientOwned](db: Session, model: type[T], patient_id: uuid.UUID) -> Sequence[T]:
    query = select(model).where(model.patient_id == patient_id)
    return db.scalars(query.order_by(model.created_at.desc(), model.id)).all()


def get_owned[T: PatientOwned](
    db: Session, model: type[T], patient_id: uuid.UUID, item_id: uuid.UUID
) -> T | None:
    return db.scalar(select(model).where(model.id == item_id, model.patient_id == patient_id))
