import uuid
from collections.abc import Sequence
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from app import models
from app.policy.access import CurrentPatient, Db
from app.schemas import notices
from app.schemas import patient as schemas
from app.services import patients

router = APIRouter(prefix="/patient", tags=["patient"])


@router.get("/profile")
def read_profile(patient: CurrentPatient, db: Db) -> schemas.MyProfile:
    return patients.my_profile(db, patient)


@router.put("/profile")
def update_profile(data: schemas.ProfileIn, patient: CurrentPatient, db: Db) -> schemas.MyProfile:
    return patients.update_profile(db, patient, data)


def _add_list(
    path: str,
    model: type[models.PatientOwned],
    body: type[BaseModel],
    output: type[BaseModel],
) -> None:
    """List, create, replace and delete for one kind of patient-owned entry."""

    @router.get(path, response_model=list[output])  # type: ignore[valid-type]
    def list_items(patient: CurrentPatient, db: Db) -> Sequence[Any]:
        return patients.list_items(db, model, patient.id)

    @router.post(path, response_model=output, status_code=201)
    def create_item(data: body, patient: CurrentPatient, db: Db) -> Any:  # type: ignore[valid-type]
        return patients.create_item(db, model, patient.id, data)

    @router.put(path + "/{item_id}", response_model=output)
    def update_item(
        item_id: uuid.UUID,
        data: body,  # type: ignore[valid-type]
        patient: CurrentPatient,
        db: Db,
    ) -> Any:
        return patients.update_item(db, model, patient.id, item_id, data)

    @router.delete(path + "/{item_id}", status_code=204)
    def delete_item(item_id: uuid.UUID, patient: CurrentPatient, db: Db) -> None:
        patients.delete_item(db, model, patient.id, item_id)


_add_list("/conditions", models.MedicalCondition, schemas.ConditionIn, schemas.ConditionOut)
_add_list("/surgeries", models.Surgery, schemas.SurgeryIn, schemas.SurgeryOut)
_add_list("/allergies", models.Allergy, schemas.AllergyIn, schemas.AllergyOut)
_add_list("/medications", models.Medication, schemas.MedicationIn, schemas.MedicationOut)
_add_list("/symptoms", models.Symptom, schemas.SymptomIn, schemas.SymptomOut)
_add_list("/emergency-contacts", models.EmergencyContact, schemas.ContactIn, schemas.ContactOut)
_add_list("/reminders", models.Reminder, notices.ReminderIn, notices.ReminderOut)
