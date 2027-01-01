"""The real-data replay, checked on a made-up person. The real file is never in the repository."""

import copy
import random
from datetime import date, timedelta

from research import real_data
from research.experiment import Event

START = date(2026, 1, 1)
HEADER = "id,date,very_active_minutes," + ",".join(real_data.COLUMNS.values())


def lines(days: int, person: str = "a"):
    rng = random.Random(1)  # noqa: S311
    yield HEADER
    for n in range(days):
        sleep = 60 if n == 3 else 420 + rng.gauss(0, 20)
        rmssd = 0 if n == 4 else 50 + rng.gauss(0, 3)
        yield (
            f"{person},{START + timedelta(days=n)},{45 if n == 5 else 0},{60 + rng.gauss(0, 1.5)},"
            f"{rmssd},{15 + rng.gauss(0, 0.3)},{97 + rng.gauss(0, 0.3)},{sleep},{7000 + n * 10}"
        )


def test_reading_drops_what_was_not_recorded_and_marks_short_nights():
    assert real_data.read(lines(34)) == []  # too few days
    ((series, vigorous),) = real_data.read(lines(80))
    assert START + timedelta(days=4) not in series["hrv_sdnn"]
    assert series["sleep"][START + timedelta(days=3)].ok is False
    assert vigorous == {START + timedelta(days=5)}
    assert min(real_data.judged_days(series)) == START + timedelta(days=real_data.WARM_UP)


def test_injected_events_change_a_copy_and_large_ones_are_found():
    ((series, vigorous),) = real_data.read(lines(120))
    original = copy.deepcopy(series)
    days = real_data.judged_days(series)
    changed, events = real_data.inject(series, days, random.Random(3))  # noqa: S311
    assert events and series == original
    touched = {
        day
        for metric, points in series.items()
        for day in points
        if changed[metric][day] != points[day]
    }
    allowed = {e.start + timedelta(days=n) for e in events for n in range(-1, e.days)}
    assert touched and touched <= allowed
    after = real_data.alerts(changed, vigorous, days, 2.0)
    before = real_data.alerts(series, vigorous, days, 2.0)
    assert after[real_data.PROPOSED] <= after[real_data.NOTICE] <= after[real_data.BASELINE]
    counts = real_data.count(events, after[real_data.BASELINE], before[real_data.BASELINE])
    assert counts["events_6"] == counts["hit_6"]


def test_counting_keeps_chance_apart_from_what_was_found():
    events = [Event("combined", START, 3, 4, True), Event("after_exercise", START, 1, 2, False)]
    counts = real_data.count(events, {START + timedelta(days=1)}, set())
    assert (counts["hit"], counts["chance"], counts["delay"]) == (1, 0, 1)
    assert (counts["explained_hit"], counts["explained_chance"]) == (1, 0)
    assert real_data.count(events, set(), {START})["chance"] == 1


def test_the_baseline_is_compared_at_the_same_alert_rate():
    assert real_data.matched_limit(0.2, {2.0: 0.6, 3.0: 0.25, 4.0: 0.1}) == 3.0
