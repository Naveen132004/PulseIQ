"""The assistant as the patient sees it: consent, asking, history. The model work is in
`app.agents`; this module decides what it is allowed to see and stores the conversation."""

import uuid
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.agents import loop, safety, tools
from app.agents.model import Model, get_model
from app.core.errors import AppError
from app.models import AssistantConsent, ChatMessage, PatientProfile
from app.schemas.personal import AssistantConsentIn, AssistantConsentOut, AssistantState
from app.services import audit, lifestyle

HISTORY_SENT = 10  # earlier messages given to the model
HISTORY_SHOWN = 100
KINDS = {"answer": "answer", "urgent": "urgent", "refused": "refused"}


def _messages(db: Session, patient_id: uuid.UUID, limit: int) -> list[ChatMessage]:
    query = select(ChatMessage).where(ChatMessage.patient_id == patient_id)
    newest = db.scalars(
        query.order_by(ChatMessage.created_at.desc(), ChatMessage.role).limit(limit)
    )
    return list(reversed(list(newest)))


def _consent(db: Session, patient_id: uuid.UUID, model: Model | None) -> AssistantConsent | None:
    """Consent counts only for the AI service the patient was told about."""
    consent = db.get(AssistantConsent, patient_id)
    if consent and model and consent.provider != model.provider:
        return None
    return consent


def state(db: Session, patient_id: uuid.UUID) -> AssistantState:
    model = get_model()
    consent = _consent(db, patient_id, model)
    return AssistantState(
        configured=model is not None,
        provider=model.provider if model else None,
        consent=AssistantConsentOut.model_validate(consent) if consent else None,
        messages=_messages(db, patient_id, HISTORY_SHOWN),
    )


def give_consent(db: Session, patient: PatientProfile, data: AssistantConsentIn) -> AssistantState:
    consent = db.get(AssistantConsent, patient.id)
    if consent is None:
        consent = AssistantConsent(patient_id=patient.id)
        db.add(consent)
    consent.use_health_data = data.use_health_data
    model = get_model()
    consent.provider = model.provider if model else None
    audit.record(db, "assistant.consent_given", patient.user_id)
    db.commit()
    return state(db, patient.id)


def clear(db: Session, patient: PatientProfile, withdraw: bool = False) -> None:
    """Deletes the conversation, and with `withdraw` the consent too."""
    db.execute(delete(ChatMessage).where(ChatMessage.patient_id == patient.id))
    if withdraw:
        db.execute(delete(AssistantConsent).where(AssistantConsent.patient_id == patient.id))
        audit.record(db, "assistant.consent_withdrawn", patient.user_id)
    db.commit()


def _no_tools(name: str, arguments: dict[str, Any]) -> Any:
    raise KeyError(name)


def ask(db: Session, patient: PatientProfile, question: str) -> list[ChatMessage]:
    """Stores the question and its answer and returns both."""
    model = get_model()
    consent = _consent(db, patient.id, model)
    if consent is None:
        raise AppError(403, "consent_needed", "Turn the assistant on before asking a question.")

    category = safety.urgent(question)
    if category:
        # An urgent message gets its fixed reply even when no AI service is set up.
        result = loop.Answer("urgent", safety.REPLIES[category])
    elif model is None:
        raise AppError(
            503, "assistant_not_configured", "The assistant is not set up on this server."
        )
    else:
        history = [
            {"role": message.role, "content": message.content}
            for message in _messages(db, patient.id, HISTORY_SENT)
        ]
        allowed = consent.use_health_data
        result = loop.answer(
            model,
            question,
            history,
            tools.DEFINITIONS if allowed else [],
            tools.runner(db, patient) if allowed else _no_tools,
            lifestyle.today(),
        )

    asked = ChatMessage(role="user", kind="question", content=question, tools_used=[])
    reply = ChatMessage(
        role="assistant", kind=KINDS[result.kind], content=result.text, tools_used=result.tools_used
    )
    for message in (asked, reply):
        message.patient_id = patient.id
        db.add(message)
    audit.record(db, f"assistant.{result.kind}", patient.user_id)
    db.commit()
    return [asked, reply]
