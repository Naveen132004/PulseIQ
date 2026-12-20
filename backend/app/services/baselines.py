"""A person's own usual range for one metric, from their earlier days only.

Pure functions. The baseline for a day never reads that day or any later day, so a result can't
leak into the range it is compared with.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import median
from typing import Literal

WINDOW_DAYS = 28
MIN_DAYS = 7
WIDTH = 2.0  # how many robust standard deviations either side of the median
MAD_TO_SD = 1.4826
MIN_SPREAD = 0.03  # of the median, so a very steady week doesn't give a range of zero


@dataclass(frozen=True, slots=True)
class Baseline:
    median: float
    low: float
    high: float
    days_used: int


def baseline(history: Iterable[tuple[date, float]], day: date) -> Baseline | None:
    """`history` is (day, value) pairs in any order. Returns None until there are enough days."""
    start = day - timedelta(days=WINDOW_DAYS)
    values = [value for when, value in history if start <= when < day]
    if len(values) < MIN_DAYS:
        return None
    middle = median(values)
    deviation = median(abs(value - middle) for value in values)
    spread = max(MAD_TO_SD * deviation, MIN_SPREAD * abs(middle))
    return Baseline(middle, middle - WIDTH * spread, middle + WIDTH * spread, len(values))


def position(value: float, usual: Baseline | None) -> Literal["below", "within", "above"] | None:
    if usual is None:
        return None
    if value < usual.low:
        return "below"
    return "above" if value > usual.high else "within"
