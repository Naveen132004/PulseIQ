"""Patient profile and health background."""

import uuid
from collections.abc import Sequence

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import CycleConsent, PatientOwned, PatientProfile
from app.repositories import owned
from app.schemas.common import age_on_today
from app.schemas.patient import MyProfile, ProfileIn, ProfileOut

NOT_FOUND = AppError(404, "not_found", "This item doesn't exist or was deleted.")
MAX_ITEMS = 500


def profile_out(profile: PatientProfile) -> ProfileOut:
    fields = {name: getattr(profile, name) for name in ProfileOut.model_fields if name != "age"}
    return ProfileOut(**fields, age=age_on_today(profile.date_of_birth))


def my_profile(db: Session, profile: PatientProfile) -> MyProfile:
    # Someone who already keeps a log can still reach it, to read or delete it.
    available = profile.gender == "female" or db.get(CycleConsent, profile.id) is not None
    return MyProfile(
        **profile_out(profile).model_dump(), gender=profile.gender, cycle_available=available
    )


def update_profile(db: Session, profile: PatientProfile, data: ProfileIn) -> MyProfile:
    for name, value in data.model_dump().items():
        setattr(profile, name, value)
    db.commit()
    return my_profile(db, profile)


def list_items[T: PatientOwned](db: Session, model: type[T], patient_id: uuid.UUID) -> Sequence[T]:
    return owned.list_owned(db, model, patient_id)


def get_item[T: PatientOwned](
    db: Session, model: type[T], patient_id: uuid.UUID, item_id: uuid.UUID
) -> T:
    item = owned.get_owned(db, model, patient_id, item_id)
    if item is None:
        raise NOT_FOUND
    return item


def create_item[T: PatientOwned](
    db: Session, model: type[T], patient_id: uuid.UUID, data: BaseModel
) -> T:
    if len(owned.list_owned(db, model, patient_id)) >= MAX_ITEMS:
        raise AppError(409, "limit_reached", "This list is full. Delete old entries first.")
    item = model(**data.model_dump())
    item.patient_id = patient_id
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_item[T: PatientOwned](
    db: Session, model: type[T], patient_id: uuid.UUID, item_id: uuid.UUID, data: BaseModel
) -> T:
    item = get_item(db, model, patient_id, item_id)
    for name, value in data.model_dump().items():
        setattr(item, name, value)
    db.commit()
    db.refresh(item)
    return item


def delete_item(
    db: Session, model: type[PatientOwned], patient_id: uuid.UUID, item_id: uuid.UUID
) -> None:
    db.delete(get_item(db, model, patient_id, item_id))
    db.commit()
