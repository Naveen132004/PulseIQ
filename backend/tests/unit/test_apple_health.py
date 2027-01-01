import io
from datetime import UTC, date, datetime

import pytest

from app.services.apple_health import NotAppleHealth, Reader, open_export
from tests.health_export import at, export, record, zipped

NOW = datetime(2026, 12, 1, tzinfo=UTC)


def read(content: bytes) -> tuple[list[dict], Reader]:
    reader = Reader(NOW)
    readings = [r for batch in reader.read(open_export(io.BytesIO(content))) for r in batch]
    return readings, reader


def test_supported_readings_are_converted():
    readings, reader = read(
        export(
            record("HeartRate", at(0), 72),
            record("OxygenSaturation", at(0), 0.97),
            record("StepCount", at(0), 500, minutes=10, source="Sample iPhone"),
            record("Sleep", at(0, 23), "AsleepCore", minutes=90),
            record("BodyMass", at(0), 70, unit="kg"),
            record("Height", at(0), 170, unit="cm"),
        )
    )
    assert [(r["metric"], r["value"], r["source"]) for r in readings] == [
        ("heart_rate", 72, "watch"),
        ("spo2", 97, "watch"),
        ("steps", 500, "phone"),
        ("sleep", 90, "watch"),
        ("weight", 70, "watch"),
    ]
    assert readings[3]["detail"] == "core"
    assert readings[3]["local_day"] == date(2026, 10, 2)  # sleep belongs to the day it ends
    assert (reader.seen, reader.unsupported, dict(reader.rejected)) == (6, 1, {})
    assert (reader.first_at, reader.last_at) == (at(0), at(1, 0, 30))


@pytest.mark.parametrize(
    ("bad", "reason"),
    [
        (record("HeartRate", at(0), 400), "out_of_range"),
        (record("HeartRate", at(0), 5), "out_of_range"),
        (record("HeartRate", at(0), "fast"), "not_a_number"),
        (record("HeartRate", at(0), "nan"), "not_a_number"),
        (record("HeartRate", at(0), 70, unit="count/s"), "unexpected_unit"),
        (record("HeartRate", at(0), 70, end=at(-1)), "ends_before_it_starts"),
        (record("HeartRate", at(90), 70), "in_the_future"),
        (record("HeartRate", "1990-01-01 08:00:00 +0530", 70), "too_old"),
        (record("HeartRate", "yesterday", 70), "unreadable_time"),
        (record("StepCount", at(0), 5000, minutes=2), "too_fast"),
        (record("StepCount", at(0), 500, minutes=3000), "longer_than_a_day"),
        (record("Sleep", at(0), "Dreaming", minutes=30), "unknown_sleep_stage"),
        (record("Sleep", at(0), "AsleepCore", minutes=0), "no_duration"),
    ],
)
def test_bad_readings_are_refused_and_counted(bad, reason):
    readings, reader = read(export(record("HeartRate", at(0), 70), bad))
    assert len(readings) == 1
    assert dict(reader.rejected) == {reason: 1}


def test_a_zip_from_the_health_app_is_accepted():
    readings, _ = read(zipped(export(record("HeartRate", at(0), 70))))
    assert len(readings) == 1


@pytest.mark.parametrize(
    "content",
    [
        b"not xml at all",
        b"<html><Record/></html>",
        export(record("HeartRate", at(0), 70))[:-20],  # cut off
        b'<!DOCTYPE HealthData [<!ENTITY a "aaaaaaaaaa">]><HealthData>&a;</HealthData>',
        b'<!DOCTYPE HealthData [<!ENTITY a SYSTEM "file:///etc/passwd">]><HealthData/>',
        zipped(b"<HealthData/>", name="notes.txt"),
        b"PK\x03\x04 not really a zip",
        b"",
    ],
)
def test_files_that_are_not_safe_exports_are_refused(content):
    with pytest.raises(NotAppleHealth):
        read(content)
