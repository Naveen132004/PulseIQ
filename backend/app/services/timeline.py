"""Everything dated in one patient's own record, in one list. The cycle log is never in it."""

import uuid
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Alert,
    Appointment,
    DeviceConnection,
    DoctorProfile,
    HealthImport,
    MedicalCondition,
    MedicalReport,
    Medication,
    SosEvent,
    Surgery,
    Symptom,
)
from app.schemas.insights import EventKind, Timeline, TimelineEvent
from app.services.directory import IST

MOST_PER_KIND = 200
VISITS = {"requested": "Requested", "accepted": "Confirmed", "completed": "Completed"}


def page(
    db: Session,
    patient_id: uuid.UUID,
    before: date | None = None,
    kinds: set[EventKind] | None = None,
    count: int = 30,
) -> Timeline:
    """Newest first. A page always ends with a whole day, so nothing is skipped between pages."""
    until = before or datetime.now(UTC).astimezone(IST).date() + timedelta(days=1)
    events = [
        event
        for event in _events(db, patient_id, until)
        if event.day < until and (not kinds or event.kind in kinds)
    ]
    events.sort(key=lambda e: (e.day, e.at or datetime.combine(e.day, time.min, IST)), reverse=True)
    if len(events) <= count:
        return Timeline(events=events, earlier=None)
    last_day = events[count - 1].day
    shown = [event for event in events if event.day >= last_day]
    return Timeline(events=shown, earlier=last_day if len(shown) < len(events) else None)


def _events(db: Session, patient_id: uuid.UUID, until: date) -> list[TimelineEvent]:
    found: list[TimelineEvent] = []
    midnight = datetime.combine(until, time.min, IST)

    def add(kind: EventKind, when: date | datetime, title: str, detail: str | None = None) -> None:
        at = when if isinstance(when, datetime) else None
        day = at.astimezone(IST).date() if at else when
        found.append(TimelineEvent(kind=kind, day=day, at=at, title=title, detail=detail))

    for alert in db.scalars(
        select(Alert)
        .where(Alert.patient_id == patient_id, Alert.day < until)
        .order_by(Alert.day.desc())
        .limit(MOST_PER_KIND)
    ):
        add("alert", alert.day, alert.title, alert.level.capitalize())
    for symptom in db.scalars(
        select(Symptom)
        .where(Symptom.patient_id == patient_id, Symptom.onset_at < midnight)
        .order_by(Symptom.onset_at.desc())
        .limit(MOST_PER_KIND)
    ):
        add("symptom", symptom.onset_at, symptom.name, f"Severity {symptom.severity} of 5")
    for report in db.scalars(
        select(MedicalReport)
        .where(MedicalReport.patient_id == patient_id, MedicalReport.report_date < until)
        .order_by(MedicalReport.report_date.desc())
        .limit(MOST_PER_KIND)
    ):
        add("report", report.report_date, report.title, "Medical record")
    for medicine in db.scalars(select(Medication).where(Medication.patient_id == patient_id)):
        if medicine.start_date:
            add("medication", medicine.start_date, f"Started {medicine.name}", medicine.dosage)
        if medicine.end_date:
            add("medication", medicine.end_date, f"Stopped {medicine.name}")
    for condition in db.scalars(
        select(MedicalCondition).where(
            MedicalCondition.patient_id == patient_id, MedicalCondition.diagnosed_on.is_not(None)
        )
    ):
        if condition.diagnosed_on:
            add("condition", condition.diagnosed_on, condition.name, "Condition recorded from")
    for surgery in db.scalars(
        select(Surgery).where(Surgery.patient_id == patient_id, Surgery.performed_on.is_not(None))
    ):
        if surgery.performed_on:
            add("surgery", surgery.performed_on, surgery.name, "Surgery")
    visits = db.execute(
        select(Appointment.starts_at, Appointment.status, DoctorProfile.full_name)
        .join(DoctorProfile, DoctorProfile.id == Appointment.doctor_id)
        .where(
            Appointment.patient_id == patient_id,
            Appointment.status.in_(VISITS),
            Appointment.starts_at < func.least(midnight, func.now()),
        )
        .order_by(Appointment.starts_at.desc())
        .limit(MOST_PER_KIND)
    )
    for starts_at, status, doctor in visits:
        add("appointment", starts_at, f"Appointment with {doctor}", VISITS[status])
    for device in db.scalars(
        select(DeviceConnection).where(DeviceConnection.patient_id == patient_id)
    ):
        if device.connected_at:
            add("device", device.connected_at, f"Connected {device.label}")
        if device.disconnected_at:
            add("device", device.disconnected_at, f"Disconnected {device.label}")
    for sent in db.scalars(
        select(HealthImport)
        .where(HealthImport.patient_id == patient_id, HealthImport.created_at < midnight)
        .order_by(HealthImport.created_at.desc())
        .limit(MOST_PER_KIND)
    ):
        add("device", sent.created_at, "Imported watch data", f"{sent.added:,} new readings")
    for sos in db.scalars(
        select(SosEvent)
        .where(SosEvent.patient_id == patient_id, SosEvent.started_at < midnight)
        .order_by(SosEvent.started_at.desc())
        .limit(MOST_PER_KIND)
    ):
        add("sos", sos.started_at, "You started an SOS", sos.status.capitalize())
    return found
