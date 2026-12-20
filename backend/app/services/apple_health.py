"""Reads an Apple Health export without trusting it.

Pure: no database and no clock of its own. Every reading is checked before it is returned, and
anything that fails is counted by reason instead of being stored.
"""

import math
import zipfile
from collections import Counter
from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import IO, Any
from xml.parsers import expat

CHUNK = 1 << 20
MAX_XML_BYTES = 2 * 1024**3
EARLIEST_YEAR = 2000
DAY = timedelta(days=1)

# Apple's name -> (our metric, the unit Apple must give, lowest and highest believable value).
# The limits only remove values a body can't produce. They are not medical thresholds.
QUANTITY_PREFIX = "HKQuantityTypeIdentifier"
QUANTITIES: dict[str, tuple[str, str, float, float]] = {
    "HeartRate": ("heart_rate", "count/min", 25, 250),
    "RestingHeartRate": ("resting_heart_rate", "count/min", 25, 150),
    "HeartRateVariabilitySDNN": ("hrv_sdnn", "ms", 1, 400),
    "RespiratoryRate": ("respiratory_rate", "count/min", 4, 70),
    "OxygenSaturation": ("spo2", "%", 50, 100),
    "StepCount": ("steps", "count", 0, 100_000),
}
MAX_STEPS_PER_MINUTE = 300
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
ASLEEP = ("core", "deep", "rem", "asleep")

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
        if end < start:
            return self._reject("ends_before_it_starts")
        if end > self.now + DAY:
            return self._reject("in_the_future")
        if start.year < EARLIEST_YEAR:
            return self._reject("too_old")
        minutes = (end - start).total_seconds() / 60
        if minutes > 24 * 60:
            return self._reject("longer_than_a_day")

        detail = None
        if quantity is None:
            metric, value, day = "sleep", minutes, end.date()
            detail = SLEEP_STAGES.get(attributes.get("value", "").removeprefix(SLEEP_PREFIX))
            if detail is None:
                return self._reject("unknown_sleep_stage")
            if minutes <= 0:
                return self._reject("no_duration")
        else:
            metric, unit, lowest, highest = quantity
            if attributes.get("unit") != unit:
                return self._reject("unexpected_unit")
            try:
                value = float(attributes.get("value", ""))
            except ValueError:
                return self._reject("not_a_number")
            if not math.isfinite(value):
                return self._reject("not_a_number")
            if metric == "spo2" and value <= 1:  # Apple writes 97% as 0.97
                value *= 100
            if not lowest <= value <= highest:
                return self._reject("out_of_range")
            if metric == "steps" and value > MAX_STEPS_PER_MINUTE * max(minutes, 1):
                return self._reject("too_fast")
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
