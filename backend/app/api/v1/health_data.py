"""A patient's imported readings and lifestyle logs."""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, File, Query, UploadFile

from app.core.errors import AppError
from app.core.rate_limit import limit
from app.policy.access import CurrentPatient, Db
from app.schemas import health
from app.services import lifestyle, measurements, wellness

router = APIRouter(prefix="/patient", tags=["health data and lifestyle"])
Days = Annotated[int, Query(ge=7, le=365)]


@router.post("/health/imports", status_code=201)
def import_export(
    file: Annotated[UploadFile, File(description="Apple Health export.zip or export.xml")],
    patient: CurrentPatient,
    db: Db,
) -> health.ImportOut:
    """Reads an Apple Health export. The file is checked, read once and not kept.

    Importing the same file again adds nothing.
    """
    limit("health-import", str(patient.id), 6, 3600)
    if (file.size or 0) > measurements.MAX_UPLOAD_BYTES:
        raise AppError(413, "file_too_large", "This file is larger than 300 MB.")
    return health.ImportOut.model_validate(measurements.import_apple_health(db, patient, file.file))


@router.get("/health/imports")
def list_imports(patient: CurrentPatient, db: Db) -> list[health.ImportOut]:
    return [health.ImportOut.model_validate(row) for row in measurements.imports(db, patient.id)]


@router.post("/health/readings", status_code=201)
def add_reading(data: health.ReadingIn, patient: CurrentPatient, db: Db) -> health.ReadingOut:
    """One reading entered by hand. It is marked as such wherever it is shown."""
    limit("reading", str(patient.id), 30)
    return health.ReadingOut.model_validate(measurements.add_reading(db, patient, data))


@router.get("/health/readings")
def list_readings(patient: CurrentPatient, db: Db) -> list[health.ReadingOut]:
    """The newest 100 readings entered by hand."""
    rows = measurements.readings_by_hand(db, patient.id)
    return [health.ReadingOut.model_validate(row) for row in rows]


@router.delete("/health/readings/{reading_id}", status_code=204)
def delete_reading(reading_id: uuid.UUID, patient: CurrentPatient, db: Db) -> None:
    measurements.delete_reading(db, patient, reading_id)


@router.delete("/health/data", status_code=204)
def delete_health_data(patient: CurrentPatient, db: Db) -> None:
    """Deletes every reading, imported or entered by hand, with summaries and import records."""
    measurements.delete_all(db, patient)


@router.get("/health/overview")
def health_overview(patient: CurrentPatient, db: Db) -> list[health.MetricOverview]:
    return measurements.overview(db, patient.id)


@router.get("/health/trends/{metric}")
def health_trend(
    metric: health.Metric, patient: CurrentPatient, db: Db, days: Days = 90
) -> health.Trend:
    """Daily values with the usual range worked out from the 28 days before each day."""
    return measurements.trend(db, patient.id, metric, days)


@router.get("/lifestyle")
def lifestyle_day(patient: CurrentPatient, db: Db, day: date | None = None) -> health.LifestyleDay:
    return lifestyle.day(db, patient.id, day or lifestyle.today())


@router.get("/lifestyle/week")
def lifestyle_week(patient: CurrentPatient, db: Db) -> list[health.DayTotals]:
    return lifestyle.week(db, patient.id, lifestyle.today())


@router.get("/wellness")
def wellness_settings(patient: CurrentPatient, db: Db) -> health.WellnessOut:
    return wellness.settings(db, patient.id)


@router.put("/wellness")
def set_wellness(data: health.WellnessIn, patient: CurrentPatient, db: Db) -> health.WellnessOut:
    """Daily goals, diet, and what a doctor told the patient to limit."""
    return wellness.save(db, patient.id, data)


@router.get("/wellness/suggestions")
def wellness_suggestions(patient: CurrentPatient, db: Db) -> health.Suggestions:
    """General suggestions from fixed rules, each with the numbers that led to it."""
    return wellness.suggestions(db, patient.id, lifestyle.today())


@router.post("/lifestyle", status_code=201)
def add_log(data: health.LogIn, patient: CurrentPatient, db: Db) -> health.LogOut:
    return health.LogOut.model_validate(lifestyle.add(db, patient.id, data))


@router.delete("/lifestyle/{log_id}", status_code=204)
def delete_log(log_id: uuid.UUID, patient: CurrentPatient, db: Db) -> None:
    lifestyle.remove(db, patient.id, log_id)
