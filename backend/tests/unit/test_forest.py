import random
from datetime import date, timedelta

from app.intelligence import forest
from app.intelligence.engine import Day

START = date(2026, 1, 1)
USUAL = {
    "resting_heart_rate": (62, 1.5),
    "hrv_sdnn": (50, 5),
    "respiratory_rate": (15, 0.4),
    "sleep": (420, 30),
}


def ordinary(days: int) -> dict[str, dict[date, Day]]:
    rng = random.Random(3)  # noqa: S311
    return {
        metric: {START + timedelta(days=n): Day(rng.gauss(mean, sd), True) for n in range(days)}
        for metric, (mean, sd) in USUAL.items()
    }


def test_a_clearly_different_day_stands_out_and_says_why():
    series = ordinary(100)
    day = START + timedelta(days=99)
    series["resting_heart_rate"][day] = Day(75, True)
    series["hrv_sdnn"][day] = Day(25, True)
    opinion = forest.Watcher(series).judge(day)
    assert opinion is not None
    assert opinion.unusual
    assert {part.metric for part in opinion.parts[:2]} == {"resting_heart_rate", "hrv_sdnn"}
    assert opinion == forest.Watcher(series).judge(day)  # the same every time


def test_later_days_never_change_an_earlier_opinion():
    series = ordinary(100)
    day = START + timedelta(days=70)
    earlier = {m: {d: v for d, v in days.items() if d <= day} for m, days in series.items()}
    assert forest.Watcher(series).judge(day) == forest.Watcher(earlier).judge(day)


def test_too_little_data_gives_no_opinion():
    assert forest.Watcher(ordinary(30)).judge(START + timedelta(days=29)) is None
    series = ordinary(100)
    day = START + timedelta(days=99)
    for metric in ("hrv_sdnn", "sleep"):
        del series[metric][day]
    assert forest.Watcher(series).judge(day) is None
    assert forest.Watcher({}).learned(day) == 0
