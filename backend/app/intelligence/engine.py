"""The context-aware monitoring engine, at the level of one value per metric per day.

Pure and deterministic: the same inputs always give the same result, and every result lists the
evidence it was built from. Nothing here is a diagnosis or a clinical threshold. Three methods live
side by side so that they can be compared on the same data:

  T  fixed limits        the same numbers for everyone
  B  personal baseline   any reading outside the person's own usual range
  P  proposed            B, plus how many signals agree, how long they last, and everyday context

A fourth, M, is machine learning and lives in forest.py. It never raises an alert.
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from typing import Literal

from app.services import baselines

VERSION = "context-1"
ONE_DAY = timedelta(days=1)

# Which direction is worth mentioning: +1 when higher than usual, -1 when lower.
CONCERN: dict[str, int] = {
    "resting_heart_rate": 1,
    "hrv_sdnn": -1,
    "respiratory_rate": 1,
    "spo2": -1,
    "sleep": -1,
}
# Readings that a hard day of exercise commonly moves. Blood oxygen and sleep are not among them.
MOVED_BY_ACTIVITY = frozenset({"resting_heart_rate", "hrv_sdnn", "respiratory_rate"})
# Method T. Generic limits used only as the comparison method. Not clinical guidance.
FIXED_LIMITS: dict[str, float] = {
    "resting_heart_rate": 100,
    "hrv_sdnn": 15,
    "respiratory_rate": 24,
    "spo2": 92,
    "sleep": 240,
}
ESTABLISHED_DAYS = 14  # a younger baseline can't support the highest level
MAX_STREAK = 7
LEVELS = (None, "notice", "attention", "important")
Level = Literal["notice", "attention", "important"]


@dataclass(frozen=True, slots=True)
class Day:
    value: float
    ok: bool = True  # False for a partial day, which is never judged or used in a range


Series = Mapping[str, Mapping[date, Day]]


@dataclass(frozen=True, slots=True)
class Signal:
    """One reading outside the person's usual range, with the range it was compared against."""

    metric: str
    day: date
    value: float
    median: float
    low: float
    high: float
    z: float
    baseline_days: int
    days_in_a_row: int = 1


@dataclass(frozen=True, slots=True)
class Assessment:
    level: Level | None
    signals: tuple[Signal, ...] = ()
    context: tuple[str, ...] = ()
    steps: tuple[str, ...] = field(default=())  # how the level was reached, in order


def _usual(series: Series, metric: str, day: date) -> baselines.Baseline | None:
    history = [(when, d.value) for when, d in series.get(metric, {}).items() if d.ok]
    return baselines.baseline(history, day)


def _z(value: float, usual: baselines.Baseline) -> float:
    return (value - usual.median) / ((usual.high - usual.median) / baselines.WIDTH)


def deviation(series: Series, metric: str, day: date, z_limit: float) -> Signal | None:
    """The reading for `day` if it is beyond `z_limit` in the direction that matters."""
    point = series.get(metric, {}).get(day)
    if point is None or not point.ok:
        return None
    usual = _usual(series, metric, day)
    if usual is None:
        return None
    z = _z(point.value, usual)
    if z * CONCERN[metric] < z_limit:
        return None
    return Signal(metric, day, point.value, usual.median, usual.low, usual.high, z, usual.days_used)


def _with_streak(series: Series, signal: Signal, z_limit: float) -> Signal:
    streak, day = 1, signal.day - ONE_DAY
    while streak < MAX_STREAK and deviation(series, signal.metric, day, z_limit):
        streak, day = streak + 1, day - ONE_DAY
    return replace(signal, days_in_a_row=streak)


def fixed_limits(series: Series, day: date) -> list[str]:
    """Method T: the metrics beyond a fixed limit on this day."""
    found = []
    for metric, limit in FIXED_LIMITS.items():
        point = series.get(metric, {}).get(day)
        if point and point.ok and (point.value - limit) * CONCERN[metric] > 0:
            found.append(metric)
    return found


def personal_baseline(series: Series, day: date, z_limit: float = baselines.WIDTH) -> list[Signal]:
    """Method B: every metric outside the person's own range on this day."""
    found = (deviation(series, metric, day, z_limit) for metric in CONCERN)
    return [signal for signal in found if signal]


def _unusually_active(series: Series, day: date, z_limit: float) -> bool:
    for when in (day - ONE_DAY, day):
        point = series.get("steps", {}).get(when)
        usual = _usual(series, "steps", when)
        if point and point.ok and usual and _z(point.value, usual) >= z_limit:
            return True
    return False


def assess(
    series: Series,
    day: date,
    *,
    vigorous_days: Collection[date] = (),
    symptom_days: Collection[date] = (),
    z_limit: float = baselines.WIDTH,
    use_context: bool = True,
) -> Assessment:
    """Method P. Returns the level for `day` with the signals and context behind it."""
    signals = tuple(
        _with_streak(series, s, z_limit) for s in personal_baseline(series, day, z_limit)
    )
    if not signals:
        return Assessment(None)
    lasting = any(signal.days_in_a_row >= 2 for signal in signals)
    several = len(signals) >= 2
    rank = 3 if (several and lasting) or len(signals) >= 3 else 2 if several or lasting else 1
    count = "1 signal" if len(signals) == 1 else f"{len(signals)} signals"
    steps = [f"{count}, {'lasting' if lasting else 'one day'}: {LEVELS[rank]}"]
    context = []

    if use_context:
        nearby = {day - ONE_DAY, day}
        if _unusually_active(series, day, z_limit):
            context.append("more_steps_than_usual")
        if nearby & set(vigorous_days):
            context.append("logged_vigorous_activity")
        if context and all(signal.metric in MOVED_BY_ACTIVITY for signal in signals):
            rank -= 1
            steps.append(f"explained by activity: {LEVELS[rank]}")
        if nearby & set(symptom_days):
            context.append("logged_symptoms")
            rank = min(rank + 1, 3)
            steps.append(f"symptoms were logged: {LEVELS[rank]}")
    if rank == 3 and min(signal.baseline_days for signal in signals) < ESTABLISHED_DAYS:
        rank = 2
        steps.append("baseline has fewer than 14 days: attention")
    return Assessment(LEVELS[rank], signals, tuple(context), tuple(steps))  # type: ignore[arg-type]
