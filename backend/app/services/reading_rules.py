"""The checks every device reading must pass, whichever way it arrived.

Pure. The limits only remove values a body or a device can't produce. They are not medical
thresholds and say nothing about health.
"""

import math
from datetime import datetime, timedelta

EARLIEST_YEAR = 2000
DAY = timedelta(days=1)
ASLEEP = ("core", "deep", "rem", "asleep")

# Metric -> lowest and highest believable value for one reading.
LIMITS: dict[str, tuple[float, float]] = {
    "heart_rate": (25, 250),
    "resting_heart_rate": (25, 150),
    "hrv_sdnn": (1, 400),
    "respiratory_rate": (4, 70),
    "spo2": (50, 100),
    "blood_pressure_systolic": (50, 260),
    "blood_pressure_diastolic": (30, 180),
    "steps": (0, 100_000),
    "active_energy": (0, 10_000),
    "total_energy": (0, 15_000),
    "exercise_minutes": (0, 1440),
    "weight": (20, 400),
}
# Totals that no person can reach in one minute.
MOST_PER_MINUTE = {"steps": 300, "active_energy": 40, "total_energy": 45}


def time_problem(start: datetime, end: datetime, now: datetime) -> str | None:
    if end < start:
        return "ends_before_it_starts"
    if end > now + DAY:
        return "in_the_future"
    if start.year < EARLIEST_YEAR:
        return "too_old"
    if end - start > DAY:
        return "longer_than_a_day"
    return None


def value_problem(metric: str, value: float, minutes: float) -> str | None:
    if not math.isfinite(value):
        return "not_a_number"
    lowest, highest = LIMITS[metric]
    if not lowest <= value <= highest:
        return "out_of_range"
    if value > MOST_PER_MINUTE.get(metric, math.inf) * max(minutes, 1):
        return "too_fast"
    return None


def pressure_problem(systolic: float, diastolic: float) -> str | None:
    problem = value_problem("blood_pressure_systolic", systolic, 0)
    problem = problem or value_problem("blood_pressure_diastolic", diastolic, 0)
    return problem or ("pressures_swapped" if diastolic >= systolic else None)
