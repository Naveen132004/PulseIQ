"""Times the pages' main requests for one synthetic person with a year of readings.

    docker compose exec -T api python -m research.speed

It runs inside the test database, which it builds and drops, and counts the SQL statements of each
request. Times depend on the computer, so compare only runs made on the same one.
"""

import json
import os
import random
import statistics
import time
from datetime import UTC, datetime, timedelta

os.environ["ENVIRONMENT"] = "test"
os.environ["POSTGRES_DB"] = "pulseiq_speed"

from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text

from alembic import command
from app.core.config import get_settings
from app.core.database import get_engine
from app.main import create_app

REPEATS = 15
DAYS = 365
DOCTORS = 400
PATHS = (
    "/patient/live",
    "/patient/live/history?metric=heart_rate&hours=24",
    "/patient/health/overview",
    "/patient/health/trends/resting_heart_rate?days=90",
    "/patient/insights",
    "/patient/intelligence",
    "/patient/alerts",
    "/patient/lifestyle/week",
    "/directory/doctors?sort=soonest",
    "/directory/hospitals",
)


def fill(client: TestClient) -> dict[str, str]:
    body = {
        "email": "speed@example.com",
        "password": "correct horse battery",
        "accept_privacy": True,
        "full_name": "Speed Test",
        "date_of_birth": "1999-05-04",
        "gender": "female",
    }
    answer = client.post("/api/v1/auth/register/patient", json=body)
    answer.raise_for_status()
    rng = random.Random(1)  # noqa: S311
    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    rows = []
    for back in range(1, DAYS + 1):
        day = now - timedelta(days=back)
        for step in range(288):  # a heart rate every five minutes
            at = day + timedelta(minutes=5 * step)
            rows.append(("heart_rate", at, 60 + rng.random() * 40, None))
        for metric, usual, noise in (
            ("resting_heart_rate", 62, 2),
            ("hrv_sdnn", 50, 5),
            ("respiratory_rate", 14.5, 0.5),
            ("spo2", 97, 0.5),
            ("steps", 7000, 1500),
            ("total_energy", 2100, 150),
            ("exercise_minutes", 30, 10),
        ):
            rows.append((metric, day, rng.gauss(usual, noise), None))
        rows.append(("sleep", day, rng.gauss(420, 30), "asleep"))
    with get_engine().begin() as db:
        db.execute(text("UPDATE users SET signup_pending = false"))
        patient = db.scalar(text("SELECT id FROM patient_profiles"))
        db.execute(
            text(
                "INSERT INTO measurements (id, patient_id, metric, start_at, end_at, local_day,"
                " value, source, detail) VALUES (gen_random_uuid(), :p, :m, :t, :t, :d, :v,"
                " 'watch', :x)"
            ),
            [{"p": patient, "m": m, "t": t, "d": t.date(), "v": v, "x": x} for m, t, v, x in rows],
        )
        db.execute(
            text(
                "WITH u AS (INSERT INTO users (id, role, email, password_hash, privacy_version,"
                " privacy_accepted_at) SELECT gen_random_uuid(), 'doctor', 'd' || n ||"
                " '@example.com', 'x', 'x', now() FROM generate_series(1, :n) n RETURNING id),"
                " d AS (INSERT INTO doctor_profiles (id, user_id, full_name, specialization,"
                " registration_no, council, verification_status) SELECT gen_random_uuid(), id,"
                " 'Dr Synthetic', 'Cardiology', 'X', 'X', 'verified' FROM u RETURNING id)"
                " INSERT INTO availability_rules (id, doctor_id, weekday, start_time, end_time)"
                " SELECT gen_random_uuid(), d.id, w, '09:00', '17:00' FROM d,"
                " generate_series(0, 4) w"
            ),
            {"n": DOCTORS},
        )
    from sqlalchemy.orm import Session

    from app.services import alerts, measurements

    with Session(get_engine()) as session:
        started = time.perf_counter()
        measurements.rebuild_summaries(session, patient)
        alerts.evaluate(session, patient)
        session.commit()
        print(f"rebuild and alerts after an import: {time.perf_counter() - started:.2f} s")
    with get_engine().connect().execution_options(isolation_level="AUTOCOMMIT") as db:
        db.execute(text("VACUUM ANALYZE"))
    return {"Authorization": f"Bearer {answer.json()['access_token']}"}


def main() -> None:
    settings = get_settings()
    admin = create_engine(
        settings.database_url.set(database="postgres"), isolation_level="AUTOCOMMIT"
    )
    with admin.connect() as db:
        db.execute(text("DROP DATABASE IF EXISTS pulseiq_speed WITH (FORCE)"))
        db.execute(text("CREATE DATABASE pulseiq_speed"))
    try:
        command.upgrade(Config("alembic.ini"), "head")
        client = TestClient(create_app())
        headers = fill(client)
        statements = 0

        @event.listens_for(get_engine(), "before_cursor_execute")
        def count(*_: object) -> None:
            nonlocal statements
            statements += 1

        print("| Request | Median ms | Slowest ms | SQL statements | Answer KB |")
        print("|---|---|---|---|---|")
        for path in PATHS:
            times = []
            for _ in range(REPEATS):
                statements = 0
                started = time.perf_counter()
                answer = client.get(f"/api/v1{path}", headers=headers)
                times.append((time.perf_counter() - started) * 1000)
            if answer.status_code == 404:
                continue
            answer.raise_for_status()
            size = len(json.dumps(answer.json())) / 1024
            print(
                f"| {path.split('?')[0]} | {statistics.median(times):.0f} | {max(times):.0f} "
                f"| {statements} | {size:.0f} |"
            )
    finally:
        get_engine().dispose()
        with admin.connect() as db:
            db.execute(text("DROP DATABASE IF EXISTS pulseiq_speed WITH (FORCE)"))


if __name__ == "__main__":
    main()
