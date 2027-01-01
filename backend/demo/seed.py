"""Loads clearly labelled sample data for demonstrations.

    python scripts/dev.py demo            # add the sample accounts if they are missing
    python scripts/dev.py demo --reset    # delete them and start again
    python scripts/dev.py demo --remove   # delete them

Everything here is made up. Nothing comes from a real person, and every account, name and data
source says "sample". The data goes in through the public API, exactly as a user would enter it,
so this is also an end-to-end check that the main workflows work. The health readings are
generated with a fixed seed; two unusual days are injected so the alerts page has something to
explain. It is not in the production image and refuses to run outside development.
"""

import os
import random
import sys
from datetime import UTC, date, datetime, timedelta, timezone
from typing import Any

import httpx
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_engine
from app.core.security import hash_password
from app.models import RoleCode, User
from app.schemas.accounts import PRIVACY_VERSION
from app.services import records

API = "http://localhost:8000/api/v1"
DOMAIN = "sample.pulseiq.example"  # a reserved name: no real mailbox can have it
PATIENT, DOCTOR, HOSPITAL, ADMIN = (
    f"{who}@{DOMAIN}" for who in ("patient", "doctor", "hospital", "admin")
)
SOURCE = "PulseIQ sample data"
SAMPLE_APP = "sample.pulseiq.example"
IST = timezone(timedelta(hours=5, minutes=30))
DAYS = 45
PDF = (
    b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
    b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
    b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 120]/Contents 4 0 R/Resources<</Font<<"
    b"/F1<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>>>>>>>endobj\n"
    b"4 0 obj<</Length 66>>stream\n"
    b"BT /F1 12 Tf 20 60 Td (Sample report. Made up for a demo.) Tj ET\n"
    b"endstream endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n"
)


class Person:
    def __init__(self, email: str, password: str) -> None:
        self.email, self.password = email, password
        self.http = httpx.Client(base_url=API, timeout=120)

    def call(self, method: str, path: str, expect: int | None = None, **kwargs: Any) -> Any:
        response = self.http.request(method, path, **kwargs)
        wanted = (expect,) if expect else (200, 201, 204)
        if response.status_code not in wanted:
            sys.exit(f"{method} {path} gave {response.status_code}: {response.text[:300]}")
        return response.json() if response.content else None

    def register(self, kind: str, **fields: Any) -> None:
        body = {"email": self.email, "password": self.password, "accept_privacy": True} | fields
        self._signed_in(self.call("POST", f"/auth/register/{kind}", json=body))
        with get_engine().begin() as db:  # sample addresses have no mailbox to receive the code
            # Labelled at once, so that a run that stops halfway leaves no unlabelled doctor.
            confirm = (
                "UPDATE users SET signup_pending = false, email_verified_at = now(), "
                "is_sample = true"
            )
            db.execute(text(f"{confirm} WHERE email = :mail"), {"mail": self.email})

    def login(self) -> bool:
        response = self.http.post(
            "/auth/login", json={"email": self.email, "password": self.password}
        )
        if response.status_code == 200:
            self._signed_in(response.json())
        return response.status_code == 200

    def _signed_in(self, session: dict[str, Any]) -> None:
        self.http.headers["Authorization"] = f"Bearer {session['access_token']}"


def _stamp(when: datetime) -> str:
    return when.strftime("%Y-%m-%d %H:%M:%S %z")


def _record(
    kind: str, start: datetime, value: object, minutes: float = 0, unit: str = "count/min"
) -> str:
    name = (
        "HKCategoryTypeIdentifierSleepAnalysis"
        if kind == "Sleep"
        else f"HKQuantityTypeIdentifier{kind}"
    )
    end = start + timedelta(minutes=minutes)
    return (
        f'<Record type="{name}" sourceName="{SOURCE}" unit="{unit}" '
        f'startDate="{_stamp(start)}" endDate="{_stamp(end)}" value="{value}"/>'
    )


def _night(rng: random.Random) -> list[tuple[str, int]]:
    """Made-up sleep stages in about the order a night has them: roughly seven hours."""
    stages: list[tuple[str, int]] = []
    for cycle in range(5):
        deep = max(30 - 7 * cycle, 4)
        stages += [
            ("light", round(rng.uniform(30, 45))),
            ("deep", deep),
            ("light", round(rng.uniform(8, 14))),
            ("rem", 8 + 6 * cycle),
            ("awake", round(rng.uniform(2, 5))),
        ]
    return stages


def phone_records(now: datetime) -> list[dict[str, Any]]:
    """Today so far, as the phone app would send it from Health Connect."""
    rng = random.Random(20270101)  # noqa: S311 - reproducible sample data, not security
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    ids = iter(range(10_000))

    def record(kind: str, **fields: Any) -> dict[str, Any]:
        times = {k: v.isoformat() if isinstance(v, datetime) else v for k, v in fields.items()}
        made = {"type": kind, "id": f"sample-{midnight:%Y%m%d}-{next(ids)}", "app": SAMPLE_APP}
        return made | {"hardware": "watch"} | times

    samples = []
    at = midnight
    while at < now:
        beat = 72 + rng.uniform(0, 30) if 8 <= at.hour <= 21 else 58 + rng.uniform(0, 6)
        samples.append({"at": at.isoformat(), "value": round(beat)})
        at += timedelta(minutes=10)
    records = [record("heart_rate", samples=samples)] if samples else []
    asleep, stages = midnight + timedelta(minutes=15), []
    start = asleep
    for stage, minutes in _night(rng):
        end = start + timedelta(minutes=minutes)
        stages.append({"stage": stage, "start": start.isoformat(), "end": end.isoformat()})
        start = end
    if start < now:
        records.append(record("sleep", start=asleep, end=start, stages=stages))
        records.append(record("spo2", at=midnight + timedelta(hours=4, minutes=30), value=97))
        records.append(record("respiratory_rate", at=midnight + timedelta(hours=4), value=15.2))
        records.append(record("resting_heart_rate", at=start, value=61))
    for hour in range(8, now.hour):
        begins = midnight + timedelta(hours=hour)
        ends = begins + timedelta(minutes=50)
        steps = round(rng.uniform(400, 800))
        records.append(record("steps", start=begins, end=ends, value=steps))
        burned = round(steps * 0.04, 1)
        records.append(record("active_energy", start=begins, end=ends, value=burned))
        records.append(record("total_energy", start=begins, end=ends, value=burned + 60))
    if now.hour >= 9:
        morning = midnight + timedelta(hours=8, minutes=5)
        records.append(record("blood_pressure", at=morning, systolic=119, diastolic=77))
    return records


# name, address, city, latitude, longitude, departments. The positions are city centres.
HOSPITALS = (
    ("Sample Lake Hospital (sample)", "2 Example Road", "Bengaluru", 12.9716, 77.5946,
     ("Dermatology", "General medicine")),
    ("Sample River Hospital (sample)", "3 Example Road", "Hyderabad", 17.3850, 78.4867,
     ("Paediatrics", "Orthopaedics")),
)  # fmt: skip
# name, specialization, years, fee, index in HOSPITALS, weekdays, from, to
DOCTORS = (
    ("Dr Sample Iyer (sample)", "Dermatology", 8, 600, 0, range(5), "10:00", "13:00"),
    ("Dr Sample Khan (sample)", "General medicine", 20, 300, 0, range(6), "09:00", "12:00"),
    ("Dr Sample Das (sample)", "Paediatrics", 5, 450, 1, (0, 2, 4), "15:00", "18:00"),
    ("Dr Sample Nair (sample)", "Orthopaedics", 15, 800, 1, (1, 3, 5), "09:30", "12:30"),
)


def fill_directory(admin: Person, password: str) -> None:
    """More made-up hospitals and doctors, so that searching and sorting have something to show."""
    places = []
    for number, (name, address, city, latitude, longitude, departments) in enumerate(HOSPITALS, 2):
        hospital = Person(f"hospital{number}@{DOMAIN}", password)
        about = {"address": address, "city": city, "phone": f"+91 44 5550 200{number}"}
        hospital.register("hospital", hospital_name=name, **about)
        hospital_id = hospital.call("GET", "/hospital/profile")["id"]
        position = {"latitude": latitude, "longitude": longitude}
        hospital.call("PUT", "/hospital/profile", json={"name": name} | about | position)
        admin.call("POST", f"/admin/hospitals/{hospital_id}/decision", json={"approve": True})
        ids = {
            department: hospital.call("POST", "/hospital/departments", json={"name": department})
            for department in departments
        }
        places.append((hospital, hospital_id, ids))
    for number, (name, field, years, fee, where, weekdays, start, end) in enumerate(DOCTORS, 2):
        hospital, hospital_id, ids = places[where]
        doctor = Person(f"doctor{number}@{DOMAIN}", password)
        about = {
            "full_name": name,
            "specialization": field,
            "registration_no": f"SAMPLE/0000{number}",
            "council": "Sample Medical Council",
        }
        doctor.register("doctor", **about)
        doctor_id = doctor.call("GET", "/doctor/profile")["id"]
        admin.call("POST", f"/admin/doctors/{doctor_id}/decision", json={"approve": True})
        hours = [{"weekday": day, "start_time": start, "end_time": end} for day in weekdays]
        doctor.call("PUT", "/doctor/availability", json={"rules": hours})
        more = {
            "qualifications": "MBBS, MD (sample)",
            "years_experience": years,
            "consultation_fee": fee,
            "bio": "A made-up doctor for demonstrations.",
            "hospital_id": hospital_id,
        }
        doctor.call("PUT", "/doctor/profile", json=about | more)
        hospital.call("POST", f"/hospital/doctors/{doctor_id}/decision", json={"approve": True})
        placed = {"department_id": ids[field]["id"], "is_active": True}
        hospital.call("PUT", f"/hospital/doctors/{doctor_id}", json=placed)


def connect_phone(patient: Person, now: datetime) -> None:
    """Goes through the same pairing and sync as the phone app."""
    added = patient.call(
        "POST", "/patient/devices", json={"kind": "health_connect", "label": "Sample phone"}
    )
    phone = httpx.Client(base_url=API, timeout=120)
    paired = phone.post("/device/pair", json={"code": added["code"]}).raise_for_status().json()
    phone.headers["Authorization"] = f"Bearer {paired['token']}"
    records = phone_records(now)
    kinds = ["heart_rate", "resting_heart_rate", "respiratory_rate", "spo2", "blood_pressure",
             "steps", "active_energy", "total_energy", "sleep"]  # fmt: skip
    for method, path, body in (
        ("PUT", "/device/state", {"permissions": kinds, "background": False}),
        ("POST", "/device/sync", {"trigger": "manual", "records": records}),
    ):
        answer = phone.request(method, path, json=body)
        if answer.status_code >= 300:
            sys.exit(f"{method} {path} gave {answer.status_code}: {answer.text[:300]}")


def health_export(today: date) -> bytes:
    """45 made-up days ending yesterday, in Apple Health export format."""
    rng = random.Random(20261220)  # noqa: S311 - reproducible sample data, not security
    rows: list[str] = []
    for back in range(DAYS, 0, -1):
        day = today - timedelta(days=back)
        at = lambda hour, minute=0: datetime(day.year, day.month, day.day, hour, minute, tzinfo=IST)  # noqa: E731, B023
        resting, variability, breathing, steps = (
            rng.gauss(60, 1.5),
            rng.gauss(50, 2.5),
            rng.gauss(15, 0.4),
            rng.gauss(7500, 1200),
        )
        if back in (3, 2):  # two unusual days in a row, with nothing to explain them
            resting, variability = resting + 13, variability - 17
        if back == 16:  # a very active day ...
            steps = 23000
        if back == 15:  # ... and a higher resting heart rate the day after
            resting += 9
        rows.append(_record("RestingHeartRate", at(7), round(resting)))
        rows.append(_record("HeartRateVariabilitySDNN", at(7, 5), round(variability), unit="ms"))
        rows.append(_record("RespiratoryRate", at(4), round(breathing, 1)))
        rows.append(_record("OxygenSaturation", at(4, 30), round(rng.uniform(96, 99)), unit="%"))
        for hour in range(24):
            beat = resting + (rng.uniform(8, 35) if 8 <= hour <= 21 else rng.uniform(-2, 4))
            rows.append(_record("HeartRate", at(hour, 20), round(beat)))
        for hour in range(8, 20):
            rows.append(_record("StepCount", at(hour), round(steps / 12), minutes=50, unit="count"))
            burned = round(steps * 0.04 / 12, 1)
            rows.append(_record("ActiveEnergyBurned", at(hour), burned, minutes=50, unit="kcal"))
        if back % 2 == 0:
            rows.append(_record("AppleExerciseTime", at(18), 30, minutes=30, unit="min"))
        if back % 3 == 0:
            upper, lower = round(rng.gauss(118, 3)), round(rng.gauss(76, 2))
            rows.append(_record("BloodPressureSystolic", at(8), upper, unit="mmHg"))
            rows.append(_record("BloodPressureDiastolic", at(8), lower, unit="mmHg"))
        start = at(0, 15)
        for stage, minutes in _night(rng):
            name = {"light": "AsleepCore", "deep": "AsleepDeep", "rem": "AsleepREM"}.get(stage)
            value = f"HKCategoryValueSleepAnalysis{name or 'Awake'}"
            rows.append(_record("Sleep", start, value, minutes, ""))
            start += timedelta(minutes=minutes)
    header = (
        '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE HealthData [\n'
        "<!ELEMENT HealthData (Record*)>\n"
        "<!ATTLIST Record type CDATA #REQUIRED value CDATA #IMPLIED>\n]>\n"
        '<HealthData locale="en_IN">\n'
    )
    return (header + "\n".join(rows) + "\n</HealthData>\n").encode()


def reset() -> None:
    with get_engine().begin() as db:
        files = text(
            "SELECT storage_key FROM medical_reports r JOIN patient_profiles p "
            "ON p.id = r.patient_id JOIN users u ON u.id = p.user_id WHERE u.email LIKE :mail"
        )
        records.delete_files(list(db.scalars(files, {"mail": f"%@{DOMAIN}"})))
        gone = db.execute(text("DELETE FROM users WHERE email LIKE :mail"), {"mail": f"%@{DOMAIN}"})
    print(f"Deleted {gone.rowcount} sample accounts and everything they owned.")


def seed(password: str) -> None:
    today = datetime.now(IST).date()
    patient = Person(PATIENT, password)
    if patient.login():
        print("The sample accounts are already there. Use --reset to rebuild them.")
        return

    with Session(get_engine()) as db:
        db.add(
            User(
                role=RoleCode.PLATFORM_ADMIN,
                email=ADMIN,
                password_hash=hash_password(password),
                privacy_version=PRIVACY_VERSION,
                privacy_accepted_at=datetime.now(UTC),
            )
        )
        db.commit()
    admin = Person(ADMIN, password)
    if not admin.login():
        sys.exit("The sample administrator could not log in.")

    hospital = Person(HOSPITAL, password)
    hospital.register(
        "hospital",
        hospital_name="Sample City Hospital (sample)",
        address="1 Example Road",
        city="Chennai",
        phone="+91 44 5550 1000",
    )
    hospital_id = hospital.call("GET", "/hospital/profile")["id"]
    admin.call("POST", f"/admin/hospitals/{hospital_id}/decision", json={"approve": True})
    hospital.call(
        "PUT",
        "/hospital/profile",
        json={
            "name": "Sample City Hospital (sample)",
            "address": "1 Example Road",
            "city": "Chennai",
            "phone": "+91 44 5550 1000",
            "latitude": 13.0827,
            "longitude": 80.2707,
        },
    )
    hospital.call("POST", "/hospital/departments", json={"name": "Cardiology"})

    doctor = Person(DOCTOR, password)
    about = {
        "full_name": "Dr Sample Rao (sample)",
        "specialization": "Cardiology",
        "registration_no": "SAMPLE/00001",
        "council": "Sample Medical Council",
    }
    doctor.register("doctor", **about)
    doctor_id = doctor.call("GET", "/doctor/profile")["id"]
    admin.call("POST", f"/admin/doctors/{doctor_id}/decision", json={"approve": True})
    hours = [{"weekday": d, "start_time": "09:00", "end_time": "17:00"} for d in range(7)]
    doctor.call("PUT", "/doctor/availability", json={"rules": hours})
    profile = about | {
        "qualifications": "MBBS, MD (sample)",
        "years_experience": 12,
        "consultation_fee": 500,
        "bio": "A made-up doctor for demonstrations.",
        "hospital_id": hospital_id,
    }
    doctor.call("PUT", "/doctor/profile", json=profile)
    hospital.call("POST", f"/hospital/doctors/{doctor_id}/decision", json={"approve": True})
    fill_directory(admin, password)

    patient.register(
        "patient", full_name="Sample Patient (sample)", date_of_birth="1996-04-12", gender="female"
    )
    patient.call(
        "PUT",
        "/patient/profile",
        json={
            "full_name": "Sample Patient (sample)",
            "date_of_birth": "1996-04-12",
            "gender": "female",
            "height_cm": 170,
            "weight_kg": 68,
            "blood_group": "O+",
        },
    )
    patient.call("POST", "/patient/conditions", json={"name": "Seasonal allergy (sample)"})
    patient.call(
        "POST", "/patient/allergies", json={"substance": "Dust (sample)", "severity": "mild"}
    )
    patient.call(
        "POST",
        "/patient/emergency-contacts",
        json={
            "name": "Sample Contact",
            "relationship_label": "Friend",
            "phone": "+91 44 5550 1001",
        },
    )
    upload = patient.call(
        "POST", "/patient/health/imports", files={"file": ("export.xml", health_export(today))}
    )
    report = patient.call(
        "POST",
        "/patient/records",
        data={
            "title": "Sample lab report (made up)",
            "category": "lab",
            "report_date": str(today - timedelta(days=10)),
        },
        files={"file": ("sample-report.pdf", PDF)},
    )
    onset = datetime.combine(today - timedelta(days=2), datetime.min.time(), IST) + timedelta(
        hours=9
    )
    patient.call(
        "POST",
        "/patient/symptoms",
        json={"name": "Tiredness (sample)", "severity": 2, "onset_at": onset.isoformat()},
    )
    for back in range(6, -1, -1):
        morning = datetime.combine(today - timedelta(days=back), datetime.min.time(), IST)
        logs: list[dict[str, Any]] = [
            {"kind": "water", "amount": 500, "at": morning + timedelta(hours=8)},
            {"kind": "water", "amount": 750, "at": morning + timedelta(hours=14)},
            {"kind": "meal", "label": "Idli and sambar", "detail": "breakfast", "amount": 320,
             "at": morning + timedelta(hours=8, minutes=30)},
            {"kind": "meal", "label": "Rice, dal and vegetables", "detail": "lunch", "amount": 600,
             "at": morning + timedelta(hours=13)},
            {"kind": "activity", "label": "Walk", "detail": "moderate", "amount": 30,
             "at": morning + timedelta(hours=7)},
            {"kind": "sleep", "amount": 410 + 5 * back, "detail": "4",
             "at": morning + timedelta(hours=6)},
        ]  # fmt: skip
        for log in logs:
            if log["at"] < datetime.now(IST):
                patient.call("POST", "/patient/lifestyle", json=log | {"at": log["at"].isoformat()})

    connect_phone(patient, datetime.now(IST))
    patient.call(
        "POST",
        "/patient/medications",
        json={"name": "Sample tablet (made up)", "dosage": "one in the morning"},
    )
    patient.call(
        "POST",
        "/patient/reminders",
        json={"label": "Take the sample tablet", "at_time": "08:00", "days": list(range(7))},
    )
    # A reading typed in, so the marking of readings entered by hand can be shown.
    patient.call(
        "POST",
        "/patient/health/readings",
        json={
            "metric": "blood_pressure",
            "systolic": 121,
            "diastolic": 78,
            "at": (datetime.now(IST) - timedelta(days=1)).isoformat(),
        },
    )
    patient.call(
        "POST",
        "/patient/reminders",
        json={"label": "Evening walk (sample)", "at_time": "18:30", "days": [0, 1, 2, 3, 4]},
    )
    booked = None
    for ahead in range(1, 8):
        day = str(today + timedelta(days=ahead))
        free = patient.call("GET", f"/directory/doctors/{doctor_id}/slots", params={"day": day})
        if free:
            visit = {"doctor_id": doctor_id, "starts_at": free[0], "reason": "Check-up (sample)"}
            patient.call("POST", "/patient/appointments", json=visit)
            booked = patient.call("GET", "/patient/appointments")[0]
            doctor.call("POST", f"/doctor/appointments/{booked['id']}/accept")
            break
    patient.call(
        "POST",
        "/patient/consents",
        json={
            "doctor_id": doctor_id,
            "scopes": ["profile_basic", "conditions_history", "measurements", "reports_selected"],
            "report_ids": [report["id"]],
            "purpose": "Sample sharing for a demonstration",
            "days": 30,
        },
    )
    with get_engine().begin() as db:  # shows the "Sample data" notice on every page
        mark = text("UPDATE users SET is_sample = true WHERE email LIKE :mail")
        db.execute(mark, {"mail": f"%@{DOMAIN}"})
    levels = [alert["level"] for alert in patient.call("GET", "/patient/alerts")]
    print(
        f"Sample data loaded: import {upload.get('status', 'done')}, {DAYS} days of readings, "
        f"alerts {levels or 'none'}, appointment {'booked' if booked else 'not booked'}."
    )
    print(
        "Log in with these made-up accounts (the other sample doctors and hospitals are "
        "only there to be found). The password is DEMO_PASSWORD in your .env file."
    )
    for label, email in (
        ("Patient", PATIENT),
        ("Doctor", DOCTOR),
        ("Hospital", HOSPITAL),
        ("Admin", ADMIN),
    ):
        print(f"  {label:9}{email}")


if __name__ == "__main__":
    if get_settings().environment != "development":
        sys.exit("Sample data can only be loaded in a development environment.")
    secret = os.environ.get("DEMO_PASSWORD", "")
    if len(secret) < 10:
        sys.exit("Set DEMO_PASSWORD (10+ characters) in .env, then run 'python scripts/dev.py up'.")
    if "--reset" in sys.argv or "--remove" in sys.argv:
        reset()
    if "--remove" not in sys.argv:
        seed(secret)
