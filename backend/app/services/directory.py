"""What any logged-in user can see: approved hospitals, verified doctors and free slots."""

import uuid
from collections.abc import Iterable, Iterator
from datetime import UTC, date, datetime, timedelta, timezone
from math import asin, cos, radians, sin, sqrt
from typing import Any, Literal

from sqlalchemy import ColumnElement, Select, func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Appointment, AvailabilityRule, Department, DoctorProfile, Hospital, User
from app.schemas.care import (
    DirectorySummary,
    DoctorPublic,
    HospitalDetail,
    HospitalPublic,
    NearbyIn,
)

# India has one time zone and no daylight saving, so a fixed offset is exact.
IST = timezone(timedelta(hours=5, minutes=30))
SLOT = timedelta(minutes=30)
BOOKING_DAYS = 60
LIVE = ("requested", "accepted")
NO_DOCTOR = AppError(404, "not_found", "This doctor isn't available on PulseIQ.")


NO_HOSPITAL = AppError(404, "not_found", "This hospital isn't available on PulseIQ.")
MAX_RESULTS = 50
EARTH_KM = 6371

# What people type, and the name the directory uses.
EVERYDAY_WORDS = {
    "Cardiology": ("heart", "cardiologist"),
    "Dermatology": ("skin", "hair", "dermatologist"),
    "Endocrinology": ("diabetes", "thyroid", "hormone", "endocrinologist"),
    "General medicine": ("general", "physician", "family", "fever"),
    "Gynaecology": ("women", "pregnancy", "gynecology", "gynaecologist", "gynecologist"),
    "Neurology": ("brain", "nerve", "neurologist"),
    "Orthopaedics": ("bone", "joint", "orthopedics", "orthopedic", "orthopaedic"),
    "Paediatrics": ("child", "children", "baby", "pediatrics", "paediatrician", "pediatrician"),
    "Psychiatry": ("mental", "psychiatrist"),
    "Pulmonology": ("lung", "chest", "breathing", "pulmonologist"),
}
Sort = Literal["name", "soonest", "fee"]


def _listed() -> Select[DoctorProfile, Hospital | None, Department | None, bool]:
    """Doctors that patients may see: verified, active, and not under an unapproved hospital."""
    return (
        select(DoctorProfile, Hospital, Department, User.is_sample)
        .join(User, User.id == DoctorProfile.user_id)
        .outerjoin(Hospital, Hospital.id == DoctorProfile.hospital_id)
        .outerjoin(Department, Department.id == DoctorProfile.department_id)
        .where(
            DoctorProfile.verification_status == "verified",
            DoctorProfile.is_active,
            User.is_active,
            or_(DoctorProfile.hospital_id.is_(None), Hospital.status == "approved"),
        )
    )


def _public(db: Session, rows: Iterable[Any]) -> list[DoctorPublic]:
    found = list(rows)
    free = next_free(db, [doctor.id for doctor, *_ in found])
    return [
        DoctorPublic(
            id=doctor.id,
            full_name=doctor.full_name,
            specialization=doctor.specialization,
            qualifications=doctor.qualifications,
            years_experience=doctor.years_experience,
            bio=doctor.bio,
            hospital_id=hospital.id if hospital else None,
            hospital_name=hospital.name if hospital else None,
            department_name=department.name if department else None,
            city=hospital.city if hospital else doctor.city,
            consultation_fee=doctor.consultation_fee,
            next_free=free.get(doctor.id),
            is_sample=is_sample,
        )
        for doctor, hospital, department, is_sample in found
    ]


def _matches(word: str) -> ColumnElement[bool]:
    """One typed word, looked for in everything a card shows."""
    meant = [name for name, words in EVERYDAY_WORDS.items() if word.lower() in words]
    return or_(
        DoctorProfile.full_name.icontains(word, autoescape=True),
        DoctorProfile.specialization.icontains(word, autoescape=True),
        DoctorProfile.specialization.in_(meant),
        DoctorProfile.city.icontains(word, autoescape=True),
        Hospital.name.icontains(word, autoescape=True),
        Hospital.city.icontains(word, autoescape=True),
        Department.name.icontains(word, autoescape=True),
    )


def search_doctors(
    db: Session,
    text: str | None = None,
    specialization: str | None = None,
    hospital_id: uuid.UUID | None = None,
    city: str | None = None,
    max_fee: int | None = None,
    within_days: int | None = None,
    sort: Sort = "name",
) -> list[DoctorPublic]:
    """Every word must match something, so "heart chennai" finds cardiologists in Chennai."""
    query = _listed()
    for word in (text or "").split()[:8]:
        query = query.where(_matches(word))
    if specialization:
        query = query.where(DoctorProfile.specialization == specialization)
    if hospital_id:
        query = query.where(DoctorProfile.hospital_id == hospital_id)
    if city:
        query = query.where(
            func.lower(func.coalesce(Hospital.city, DoctorProfile.city)) == city.lower()
        )
    if max_fee is not None:
        query = query.where(DoctorProfile.consultation_fee <= max_fee)
    rows = db.execute(query.order_by(DoctorProfile.full_name, DoctorProfile.id).limit(500))
    found = _public(db, rows)
    if within_days is not None:
        last = datetime.now(IST).date() + timedelta(days=within_days)
        found = [d for d in found if d.next_free and d.next_free.astimezone(IST).date() <= last]
    never = datetime.max.replace(tzinfo=UTC)
    if sort == "soonest":
        found.sort(key=lambda d: d.next_free or never)
    elif sort == "fee":
        found.sort(key=lambda d: (d.consultation_fee is None, d.consultation_fee or 0))
    return found[:MAX_RESULTS]


def get_doctor(db: Session, doctor_id: uuid.UUID) -> DoctorPublic:
    rows = db.execute(_listed().where(DoctorProfile.id == doctor_id)).all()
    if not rows:
        raise NO_DOCTOR
    return _public(db, rows)[0]


# Hospitals


def _hospital_rows(
    db: Session, *conditions: ColumnElement[bool]
) -> list[tuple[Hospital, HospitalPublic]]:
    """Approved hospitals with their departments and the number of doctors patients can book."""
    rows = db.execute(
        select(Hospital, User.is_sample)
        .join(User, User.id == Hospital.admin_user_id)
        .where(Hospital.status == "approved", User.is_active, *conditions)
        .order_by(Hospital.name, Hospital.id)
        .limit(200)
    ).all()
    ids = [hospital.id for hospital, _ in rows]
    departments: dict[uuid.UUID, list[str]] = {}
    for hospital_id, name in db.execute(
        select(Department.hospital_id, Department.name)
        .where(Department.hospital_id.in_(ids))
        .order_by(Department.name)
    ):
        departments.setdefault(hospital_id, []).append(name)
    listed = _listed().where(DoctorProfile.hospital_id.in_(ids)).subquery()
    counts = {
        hospital_id: count
        for hospital_id, count in db.execute(
            select(listed.c.hospital_id, func.count()).group_by(listed.c.hospital_id)
        )
    }
    return [
        (
            hospital,
            HospitalPublic(
                id=hospital.id,
                name=hospital.name,
                address=hospital.address,
                city=hospital.city,
                phone=hospital.phone,
                website=hospital.website,
                latitude=hospital.latitude,
                longitude=hospital.longitude,
                departments=departments.get(hospital.id, []),
                doctors=counts.get(hospital.id, 0),
                is_sample=is_sample,
            ),
        )
        for hospital, is_sample in rows
    ]


def hospitals(
    db: Session, text: str | None = None, city: str | None = None
) -> list[HospitalPublic]:
    conditions: list[ColumnElement[bool]] = []
    for word in (text or "").split()[:8]:
        has_department = (
            select(Department.id)
            .where(
                Department.hospital_id == Hospital.id,
                Department.name.icontains(word, autoescape=True),
            )
            .exists()
        )
        conditions.append(
            or_(
                Hospital.name.icontains(word, autoescape=True),
                Hospital.city.icontains(word, autoescape=True),
                Hospital.address.icontains(word, autoescape=True),
                has_department,
            )
        )
    if city:
        conditions.append(func.lower(Hospital.city) == city.lower())
    return [public for _, public in _hospital_rows(db, *conditions)]


def distance_km(from_: tuple[float, float], to: tuple[float, float]) -> float:
    """In a straight line. The way by road is longer."""
    lat1, lon1, lat2, lon2 = map(radians, (*from_, *to))
    half = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_KM * asin(sqrt(half))


def hospitals_near(db: Session, here: NearbyIn) -> list[HospitalPublic]:
    """Registered hospitals that gave their position, nearest first. The location isn't stored."""
    near = []
    for hospital, public in _hospital_rows(db, Hospital.latitude.is_not(None)):
        place = (hospital.latitude or 0, hospital.longitude or 0)
        away = distance_km((here.latitude, here.longitude), place)
        if away <= here.radius_km:
            near.append(public.model_copy(update={"distance_km": round(away, 1)}))
    return sorted(near, key=lambda public: public.distance_km or 0)


def get_hospital(db: Session, hospital_id: uuid.UUID) -> HospitalDetail:
    rows = _hospital_rows(db, Hospital.id == hospital_id)
    if not rows:
        raise NO_HOSPITAL
    doctors = search_doctors(db, hospital_id=hospital_id)
    return HospitalDetail(**rows[0][1].model_dump(), doctor_list=doctors)


def summary(db: Session, outside_search: bool, town_search: bool) -> DirectorySummary:
    listed = _listed().subquery()
    open_hospitals = [public for _, public in _hospital_rows(db)]
    cities = {public.city for public in open_hospitals}
    cities |= {city for city in db.scalars(select(listed.c.city).distinct()) if city}
    return DirectorySummary(
        doctors=db.scalar(select(func.count()).select_from(listed)) or 0,
        hospitals=len(open_hospitals),
        cities=sorted(cities),
        outside_search=outside_search,
        town_search=town_search,
    )


# Free times


def _slots(
    rules: Iterable[AvailabilityRule], day: date, now: datetime, taken: set[datetime]
) -> list[datetime]:
    slots = set()
    for rule in rules:
        if rule.weekday != day.weekday():
            continue
        slot = datetime.combine(day, rule.start_time, IST)
        end = datetime.combine(day, rule.end_time, IST)
        while slot + SLOT <= end:
            if slot > now and slot not in taken:
                slots.add(slot)
            slot += SLOT
    return sorted(slots)


def _booking_days(today: date) -> Iterator[date]:
    return (today + timedelta(days=offset) for offset in range(BOOKING_DAYS + 1))


def _taken(
    db: Session, doctor_ids: list[uuid.UUID], start: datetime, end: datetime
) -> dict[uuid.UUID, set[datetime]]:
    taken: dict[uuid.UUID, set[datetime]] = {}
    for doctor_id, starts_at in db.execute(
        select(Appointment.doctor_id, Appointment.starts_at).where(
            Appointment.doctor_id.in_(doctor_ids),
            Appointment.status.in_(LIVE),
            Appointment.starts_at >= start,
            Appointment.starts_at < end,
        )
    ):
        taken.setdefault(doctor_id, set()).add(starts_at)
    return taken


def next_free(db: Session, doctor_ids: list[uuid.UUID]) -> dict[uuid.UUID, datetime]:
    """The first time that can be booked with each doctor. Doctors without one are left out."""
    now = datetime.now(UTC)
    today = now.astimezone(IST).date()
    rules: dict[uuid.UUID, list[AvailabilityRule]] = {}
    for rule in db.scalars(
        select(AvailabilityRule).where(AvailabilityRule.doctor_id.in_(doctor_ids))
    ):
        rules.setdefault(rule.doctor_id, []).append(rule)
    taken = _taken(db, doctor_ids, now, now + timedelta(days=BOOKING_DAYS + 1))
    found = {}
    for doctor_id, hours in rules.items():
        for day in _booking_days(today):
            if slots := _slots(hours, day, now, taken.get(doctor_id, set())):
                found[doctor_id] = slots[0]
                break
    return found


def free_slots(db: Session, doctor_id: uuid.UUID, day: date) -> list[datetime]:
    """Half-hour slots on one Indian calendar day that are in the future and not taken."""
    get_doctor(db, doctor_id)
    now = datetime.now(UTC)
    if day not in _booking_days(now.astimezone(IST).date()):
        return []
    rules = db.scalars(select(AvailabilityRule).where(AvailabilityRule.doctor_id == doctor_id))
    start = datetime.combine(day, datetime.min.time(), IST)
    taken = _taken(db, [doctor_id], start, start + timedelta(days=1))
    return _slots(rules, day, now, taken.get(doctor_id, set()))
