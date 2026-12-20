"""Builds small, made-up Apple Health exports for tests. Nothing here comes from a real person."""

import io
import zipfile
from datetime import date, datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
START = date(2026, 10, 1)
HEADER = b"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE HealthData [
<!ELEMENT HealthData (Record*)>
<!ATTLIST Record type CDATA #REQUIRED value CDATA #IMPLIED>
]>
<HealthData locale="en_IN">
"""
UNITS = {
    "HeartRate": "count/min",
    "RestingHeartRate": "count/min",
    "HeartRateVariabilitySDNN": "ms",
    "RespiratoryRate": "count/min",
    "OxygenSaturation": "%",
    "StepCount": "count",
}


def at(day: int, hour: int = 8, minute: int = 0) -> datetime:
    """A time on the given day number, counted from START."""
    return datetime(START.year, START.month, START.day, hour, minute, tzinfo=IST) + timedelta(
        days=day
    )


def _stamp(when: datetime | str) -> str:
    return when if isinstance(when, str) else when.strftime("%Y-%m-%d %H:%M:%S %z")


def record(
    kind: str,
    start: datetime | str,
    value: object,
    minutes: float = 0,
    source: str = "Sample Watch",
    unit: str | None = None,
    end: datetime | str | None = None,
) -> str:
    if kind == "Sleep":
        name = "HKCategoryTypeIdentifierSleepAnalysis"
        value = f"HKCategoryValueSleepAnalysis{value}"
    else:
        name = f"HKQuantityTypeIdentifier{kind}"
    if end is None:
        end = start if isinstance(start, str) else start + timedelta(minutes=minutes)
    unit = unit or UNITS.get(kind, "count")
    return (
        f'<Record type="{name}" sourceName="{source}" unit="{unit}" '
        f'startDate="{_stamp(start)}" endDate="{_stamp(end)}" value="{value}"/>'
    )


def export(*records: str) -> bytes:
    return HEADER + "\n".join(records).encode() + b"\n</HealthData>\n"


def zipped(content: bytes, name: str = "apple_health_export/export.xml") -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(name, content)
        archive.writestr("apple_health_export/export_cda.xml", "<ClinicalDocument/>")
    return buffer.getvalue()
