import uuid
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, File, Form, Query, Response, UploadFile

from app.core.rate_limit import limit
from app.models import MedicalReport
from app.policy.access import CurrentPatient, Db
from app.schemas.common import PastDate
from app.schemas.patient import ReportCategory, ReportIn, ReportOut, ReportPage
from app.services import patients, records

router = APIRouter(prefix="/patient/records", tags=["medical records"])


@router.get("")
def search_records(
    patient: CurrentPatient,
    db: Db,
    q: Annotated[str | None, Query(max_length=100)] = None,
    category: ReportCategory | None = None,
    cursor: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ReportPage:
    return records.search(db, patient.id, q, category, cursor, limit)


@router.post("", status_code=201)
def upload_record(
    patient: CurrentPatient,
    db: Db,
    file: Annotated[UploadFile, File(description="PDF, JPG or PNG, up to 15 MB")],
    title: Annotated[str, Form(min_length=1, max_length=150, pattern=r"\S")],
    category: Annotated[ReportCategory, Form()],
    report_date: Annotated[PastDate, Form()],
    description: Annotated[str | None, Form(max_length=1000)] = None,
) -> ReportOut:
    limit("upload", str(patient.id), 20)
    data = ReportIn(
        title=title, category=category, report_date=report_date, description=description
    )
    content = file.file.read(records.MAX_FILE_BYTES + 1)
    return ReportOut.model_validate(records.upload(db, patient, data, file.filename, content))


@router.put("/{report_id}")
def update_record(
    report_id: uuid.UUID, data: ReportIn, patient: CurrentPatient, db: Db
) -> ReportOut:
    report = patients.update_item(db, MedicalReport, patient.id, report_id, data)
    return ReportOut.model_validate(report)


@router.get(
    "/{report_id}/content",
    response_class=Response,
    responses={200: {"content": {"application/octet-stream": {}}}},
)
def read_record_file(report_id: uuid.UUID, patient: CurrentPatient, db: Db) -> Response:
    report, content = records.read_file(db, patient, report_id)
    return Response(
        content,
        media_type=report.mime_type,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(report.filename)}"},
    )


@router.delete("/{report_id}", status_code=204)
def delete_record(report_id: uuid.UUID, patient: CurrentPatient, db: Db) -> None:
    records.delete(db, patient, report_id)
