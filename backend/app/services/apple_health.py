"""Reads an Apple Health export without trusting it.

Pure: no database and no clock of its own. Every reading is checked before it is returned, and
anything that fails is counted by reason instead of being stored.
"""

import zipfile
from collections import Counter
from collections.abc import Iterator
from datetime import datetime
from typing import IO, Any
from xml.parsers import expat

from app.services import reading_rules

CHUNK = 1 << 20
MAX_XML_BYTES = 2 * 1024**3

# Apple's name -> (our metric, the units Apple may give with the factor that converts each to ours).
QUANTITY_PREFIX = "HKQuantityTypeIdentifier"
PER_MINUTE = {"count/min": 1.0}
ENERGY = {"kcal": 1.0, "Cal": 1.0, "kJ": 1 / 4.184}
QUANTITIES: dict[str, tuple[str, dict[str, float]]] = {
    "HeartRate": ("heart_rate", PER_MINUTE),
    "RestingHeartRate": ("resting_heart_rate", PER_MINUTE),
    "HeartRateVariabilitySDNN": ("hrv_sdnn", {"ms": 1.0}),
    "RespiratoryRate": ("respiratory_rate", PER_MINUTE),
    "OxygenSaturation": ("spo2", {"%": 1.0}),
    "BloodPressureSystolic": ("blood_pressure_systolic", {"mmHg": 1.0}),
    "BloodPressureDiastolic": ("blood_pressure_diastolic", {"mmHg": 1.0}),
    "StepCount": ("steps", {"count": 1.0}),
    "ActiveEnergyBurned": ("active_energy", ENERGY),
    "AppleExerciseTime": ("exercise_minutes", {"min": 1.0}),
    "BodyMass": ("weight", {"kg": 1.0, "g": 0.001, "lb": 0.45359237, "st": 6.35029318}),
}
SLEEP_TYPE = "HKCategoryTypeIdentifierSleepAnalysis"
SLEEP_PREFIX = "HKCategoryValueSleepAnalysis"
SLEEP_STAGES = {
    "InBed": "in_bed",
    "Awake": "awake",
    "AsleepCore": "core",
    "AsleepDeep": "deep",
    "AsleepREM": "rem",
    "AsleepUnspecified": "asleep",
    "Asleep": "asleep",
}
Reading = dict[str, Any]


class NotAppleHealth(ValueError):
    """The file isn't an Apple Health export that can be read safely."""


def _forbidden(*_: object) -> int:
    raise NotAppleHealth("This file uses XML features that PulseIQ does not accept.")


def _time(text: str) -> datetime:
    """Apple writes "2026-11-02 08:15:00 +0530"."""
    if len(text) != 25:
        raise ValueError(text)
    return datetime.fromisoformat(f"{text[:10]}T{text[11:19]}{text[20:23]}:{text[23:]}")


def _source(name: str) -> str:
    lowered = name.lower()
    if "watch" in lowered:
        return "watch"
    return "phone" if "phone" in lowered else "other"


def open_export(file: IO[bytes]) -> IO[bytes]:
    """Accepts export.xml itself or the export.zip that the Health app produces."""
    is_zip = file.read(2) == b"PK"
    file.seek(0)
    if not is_zip:
        return file
    try:
        archive = zipfile.ZipFile(file)
    except zipfile.BadZipFile as exc:
        raise NotAppleHealth("This zip file can't be opened.") from exc
    found = [i for i in archive.infolist() if i.filename.rsplit("/", 1)[-1] == "export.xml"]
    if len(found) != 1:
        raise NotAppleHealth("This zip file doesn't contain an Apple Health export.xml.")
    if found[0].file_size > MAX_XML_BYTES:
        raise NotAppleHealth("This export is too large.")
    return archive.open(found[0])


class Reader:
    """Streams an export. After reading, the counters say what was seen and why any was refused."""

    def __init__(self, now: datetime) -> None:
        self.now = now
        self.seen = 0
        self.unsupported = 0
        self.rejected: Counter[str] = Counter()
        self.first_at: datetime | None = None
        self.last_at: datetime | None = None
        self._root: str | None = None
        self._batch: list[Reading] = []

    def read(self, stream: IO[bytes]) -> Iterator[list[Reading]]:
        parser = expat.ParserCreate()
        parser.StartElementHandler = self._start
        # Entities are how XML files attack their readers. A real export declares none.
        parser.EntityDeclHandler = _forbidden
        parser.ExternalEntityRefHandler = _forbidden
        total = 0
        try:
            while chunk := stream.read(CHUNK):
                total += len(chunk)
                if total > MAX_XML_BYTES:  # the size in a zip header can lie
                    raise NotAppleHealth("This export is too large.")
                parser.Parse(chunk, False)
                if self._batch:
                    yield self._batch
                    self._batch = []
            parser.Parse(b"", True)
        except (expat.ExpatError, zipfile.BadZipFile, EOFError) as exc:
            raise NotAppleHealth("This file is damaged or isn't an Apple Health export.") from exc
        if self._root != "HealthData":
            raise NotAppleHealth("This file isn't an Apple Health export.")
        if self._batch:
            yield self._batch

    def _start(self, name: str, attributes: dict[str, str]) -> None:
        if self._root is None:
            self._root = name
            if name != "HealthData":
                raise NotAppleHealth("This file isn't an Apple Health export.")
        if name != "Record":
            return
        self.seen += 1
        kind = attributes.get("type", "")
        quantity = QUANTITIES.get(kind.removeprefix(QUANTITY_PREFIX))
        if quantity is None and kind != SLEEP_TYPE:
            self.unsupported += 1
            return
        try:
            start = _time(attributes.get("startDate", ""))
            end = _time(attributes.get("endDate", ""))
        except ValueError:
            return self._reject("unreadable_time")
        if problem := reading_rules.time_problem(start, end, self.now):
            return self._reject(problem)
        minutes = (end - start).total_seconds() / 60

        detail = None
        if quantity is None:
            metric, value, day = "sleep", minutes, end.date()
            detail = SLEEP_STAGES.get(attributes.get("value", "").removeprefix(SLEEP_PREFIX))
            if detail is None:
                return self._reject("unknown_sleep_stage")
            if minutes <= 0:
                return self._reject("no_duration")
        else:
            metric, units = quantity
            factor = units.get(attributes.get("unit", ""))
            if factor is None:
                return self._reject("unexpected_unit")
            try:
                value = float(attributes.get("value", "")) * factor
            except ValueError:
                return self._reject("not_a_number")
            if metric == "spo2" and value <= 1:  # Apple writes 97% as 0.97
                value *= 100
            if problem := reading_rules.value_problem(metric, value, minutes):
                return self._reject(problem)
            day = start.date()

        self.first_at = min(self.first_at or start, start)
        self.last_at = max(self.last_at or end, end)
        self._batch.append(
            {
                "metric": metric,
                "start_at": start,
                "end_at": end,
                "local_day": day,
                "value": value,
                "source": _source(attributes.get("sourceName", "")),
                "detail": detail,
            }
        )
        return None

    def _reject(self, reason: str) -> None:
        self.rejected[reason] += 1
