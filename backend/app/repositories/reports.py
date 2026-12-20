import uuid
from collections.abc import Sequence
from datetime import date

from sqlalchemy import or_, select, tuple_
from sqlalchemy.orm import Session

from app.models import MedicalReport


def search_reports(
    db: Session,
    patient_id: uuid.UUID,
    text: str | None,
    category: str | None,
    after: tuple[date, uuid.UUID] | None,
    limit: int,
) -> Sequence[MedicalReport]:
    """Newest first. `after` is the last row of the previous page."""
    query = select(MedicalReport).where(MedicalReport.patient_id == patient_id)
    if text:
        query = query.where(
            or_(
                MedicalReport.title.icontains(text, autoescape=True),
                MedicalReport.description.icontains(text, autoescape=True),
            )
        )
    if category:
        query = query.where(MedicalReport.category == category)
    if after:
        query = query.where(tuple_(MedicalReport.report_date, MedicalReport.id) < after)
    query = query.order_by(MedicalReport.report_date.desc(), MedicalReport.id.desc())
    return db.scalars(query.limit(limit)).all()
