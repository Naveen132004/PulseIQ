"""The assistant and the cycle log. Patient only; nothing here is visible to anyone else."""

from datetime import date

from fastapi import APIRouter

from app.core.rate_limit import limit
from app.policy.access import CurrentPatient, Db
from app.schemas import personal
from app.services import assistant, cycle

router = APIRouter(prefix="/patient", tags=["assistant and cycle log"])


@router.get("/assistant")
def assistant_state(patient: CurrentPatient, db: Db) -> personal.AssistantState:
    return assistant.state(db, patient.id)


@router.put("/assistant/consent")
def assistant_consent(
    data: personal.AssistantConsentIn, patient: CurrentPatient, db: Db
) -> personal.AssistantState:
    """Needed before the first question. Questions go to an outside AI service; readings and
    records go only if `use_health_data` is true."""
    return assistant.give_consent(db, patient, data)


@router.delete("/assistant/consent", status_code=204)
def assistant_withdraw(patient: CurrentPatient, db: Db) -> None:
    """Turns the assistant off and deletes the conversation."""
    assistant.clear(db, patient, withdraw=True)


@router.post("/assistant/messages", status_code=201)
def assistant_ask(
    data: personal.AskIn, patient: CurrentPatient, db: Db
) -> list[personal.ChatMessageOut]:
    """Returns the stored question and the reply. `kind` says what the reply is: `answer` from
    the AI model, `urgent` (fixed emergency text, no model involved) or `refused` (fixed text,
    because the model's draft broke a safety rule)."""
    limit("assistant", str(patient.id), 20, 600)
    messages = assistant.ask(db, patient, data.message)
    return [personal.ChatMessageOut.model_validate(message) for message in messages]


@router.delete("/assistant/messages", status_code=204)
def assistant_clear(patient: CurrentPatient, db: Db) -> None:
    assistant.clear(db, patient)


@router.get("/cycle")
def cycle_state(patient: CurrentPatient, db: Db) -> personal.CycleState:
    return cycle.state(db, patient.id)


@router.put("/cycle")
def cycle_enable(
    data: personal.CycleEnableIn, patient: CurrentPatient, db: Db
) -> personal.CycleState:
    """Turns the cycle log on. It is never shared with doctors, contacts or the assistant."""
    return cycle.enable(db, patient)


@router.delete("/cycle", status_code=204)
def cycle_disable(patient: CurrentPatient, db: Db) -> None:
    """Turns the cycle log off and deletes every entry."""
    cycle.disable(db, patient)


@router.put("/cycle/logs/{day}")
def cycle_save(
    day: date, data: personal.CycleLogIn, patient: CurrentPatient, db: Db
) -> personal.CycleState:
    return cycle.save(db, patient, day, data)


@router.delete("/cycle/logs/{day}", status_code=204)
def cycle_remove(day: date, patient: CurrentPatient, db: Db) -> None:
    cycle.remove(db, patient, day)
