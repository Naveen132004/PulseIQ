"""Medical report storage. Files are encrypted before they reach object storage."""

import base64
import re
import uuid
from datetime import date

import structlog
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.crypto import decrypt, encrypt
from app.core.errors import AppError
from app.integrations.storage import get_storage
from app.models import MedicalReport, PatientProfile
from app.repositories.reports import search_reports
from app.schemas.patient import ReportIn, ReportOut, ReportPage
from app.services import audit
from app.services.patients import get_item

log = structlog.get_logger()

MAX_FILE_BYTES = 15 * 1024 * 1024
MAX_REPORTS = 500
SIGNATURES = {
    b"%PDF-": ("application/pdf", ".pdf"),
    b"\xff\xd8\xff": ("image/jpeg", ".jpg"),
    b"\x89PNG\r\n\x1a\n": ("image/png", ".png"),
}


def detect_type(content: bytes) -> tuple[str, str]:
    """Trusts the file's own bytes, not its name or the browser's claim."""
    for signature, result in SIGNATURES.items():
        if content.startswith(signature):
            return result
    raise AppError(415, "unsupported_file", "Upload a PDF, JPG or PNG file.")


def clean_filename(name: str | None, extension: str) -> str:
    stem = re.split(r"[/\\]", name or "")[-1].rsplit(".", 1)[0]
    stem = re.sub(r"[^\w \-().]", "", stem).strip(" .")[:100]
    return (stem or "report") + extension


def _encode_cursor(row: MedicalReport) -> str:
    return base64.urlsafe_b64encode(f"{row.report_date}|{row.id}".encode()).decode()


def _decode_cursor(cursor: str) -> tuple[date, uuid.UUID]:
    try:
        day, item_id = base64.urlsafe_b64decode(cursor).decode().split("|")
        return date.fromisoformat(day), uuid.UUID(item_id)
    except ValueError as exc:
        raise AppError(400, "bad_cursor", "Reload the list and try again.") from exc


def search(
    db: Session,
    patient_id: uuid.UUID,
    text: str | None,
    category: str | None,
    cursor: str | None,
    limit: int,
) -> ReportPage:
    after = _decode_cursor(cursor) if cursor else None
    rows = search_reports(db, patient_id, text, category, after, limit + 1)
    page = rows[:limit]
    return ReportPage(
        items=[ReportOut.model_validate(row) for row in page],
        next_cursor=_encode_cursor(page[-1]) if len(rows) > limit else None,
    )


def upload(
    db: Session, patient: PatientProfile, data: ReportIn, filename: str | None, content: bytes
) -> MedicalReport:
    if len(content) > MAX_FILE_BYTES:
        raise AppError(413, "too_large", "The file is larger than 15 MB.")
    mime_type, extension = detect_type(content)
    if len(search_reports(db, patient.id, None, None, None, MAX_REPORTS)) >= MAX_REPORTS:
        raise AppError(409, "limit_reached", "You have reached the limit of 500 reports.")
    key = f"reports/{uuid.uuid4()}"
    bucket = get_settings().s3_bucket
    get_storage().put_object(Bucket=bucket, Key=key, Body=encrypt(content, key))
    report = MedicalReport(
        id=uuid.uuid4(),
        patient_id=patient.id,
        **data.model_dump(),
        filename=clean_filename(filename, extension),
        mime_type=mime_type,
        size_bytes=len(content),
        storage_key=key,
    )
    try:
        db.add(report)
        audit.record(db, "report.uploaded", patient.user_id, report.id)
        db.commit()
    except Exception:
        db.rollback()
        _delete_file(key)
        raise
    db.refresh(report)
    return report


def read_file(
    db: Session, patient: PatientProfile, report_id: uuid.UUID, reader: uuid.UUID | None = None
) -> tuple[MedicalReport, bytes]:
    """`reader` is the user opening the file when it isn't the patient."""
    report = get_item(db, MedicalReport, patient.id, report_id)
    stored = get_storage().get_object(Bucket=get_settings().s3_bucket, Key=report.storage_key)
    content = decrypt(stored["Body"].read(), report.storage_key)
    audit.record(db, "report.opened", reader or patient.user_id, report.id)
    db.commit()
    return report, content


def delete(db: Session, patient: PatientProfile, report_id: uuid.UUID) -> None:
    report = get_item(db, MedicalReport, patient.id, report_id)
    key = report.storage_key
    db.delete(report)
    audit.record(db, "report.deleted", patient.user_id, report.id)
    db.commit()
    _delete_file(key)


def delete_files(keys: list[str]) -> None:
    """Stops at the first failure. Deleting a file that is already gone counts as success."""
    try:
        for key in keys:
            get_storage().delete_object(Bucket=get_settings().s3_bucket, Key=key)
    except Exception as exc:
        log.error("file_deletion_failed", error_type=type(exc).__name__)
        message = "Your files can't be deleted right now, so nothing was changed. Try again later."
        raise AppError(503, "unavailable", message) from exc


def _delete_file(key: str) -> None:
    try:
        get_storage().delete_object(Bucket=get_settings().s3_bucket, Key=key)
    except Exception as exc:
        # The file is encrypted and unreachable, but it must still be cleaned up.
        log.error("orphaned_file", storage_key=key, error_type=type(exc).__name__)
