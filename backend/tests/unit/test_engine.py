from datetime import date, timedelta

import pytest

from app.intelligence import engine, explain
from app.intelligence.engine import Day, assess

TODAY = date(2026, 11, 20)
USUAL = {
    "resting_heart_rate": [60, 61, 59, 60, 62],
    "hrv_sdnn": [50, 52, 48, 51, 49],
    "respiratory_rate": [14, 14.5, 13.5, 14, 14.2],
    "spo2": [97, 98, 97, 96, 97],
    "sleep": [420, 440, 400, 430, 410],
    "steps": [6000, 7000, 5000, 6500, 5500],
}
UNUSUAL = {
    "resting_heart_rate": 80,
    "hrv_sdnn": 25,
    "respiratory_rate": 19,
    "spo2": 90,
    "sleep": 200,
}


def series(history_days: int = 20, **changes: list[float]):
    """A steady history ending yesterday, then `changes[metric]` on the last days up to TODAY."""
    built: dict[str, dict[date, Day]] = {}
    for metric, pattern in USUAL.items():
        built[metric] = {
            TODAY - timedelta(days=history_days - i): Day(pattern[i % len(pattern)])
            for i in range(history_days + 1)
        }
        for back, value in enumerate(reversed(changes.get(metric, []))):
            built[metric][TODAY - timedelta(days=back)] = Day(value)
    return built


def level(**changes: list[float]):
    return assess(series(**changes), TODAY).level


def test_an_ordinary_day_raises_nothing():
    result = assess(series(), TODAY)
    assert (result.level, result.signals) == (None, ())


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"resting_heart_rate": [80]}, "notice"),
        ({"resting_heart_rate": [80, 80]}, "attention"),
        ({"resting_heart_rate": [80], "hrv_sdnn": [25]}, "attention"),
        ({"resting_heart_rate": [80, 80], "hrv_sdnn": [25, 25]}, "important"),
        ({"resting_heart_rate": [80], "hrv_sdnn": [25], "respiratory_rate": [19]}, "important"),
        ({"sleep": [200]}, "notice"),
        ({"spo2": [90, 90]}, "attention"),
    ],
)
def test_more_signals_and_longer_runs_raise_the_level(changes, expected):
    assert level(**changes) == expected


@pytest.mark.parametrize(
    "harmless",
    [{"resting_heart_rate": [45]}, {"hrv_sdnn": [90]}, {"sleep": [600]}, {"steps": [30000]}],
)
def test_changes_in_the_other_direction_are_not_signals(harmless):
    assert level(**harmless) is None


def test_activity_explains_heart_signals_but_not_blood_oxygen():
    active = {"steps": [25000, 6000]}  # a very active day yesterday
    explained = assess(series(resting_heart_rate=[80], **active), TODAY)
    assert (explained.level, explained.context) == (None, ("more_steps_than_usual",))
    assert len(explained.signals) == 1  # still recorded as evidence
    assert assess(series(resting_heart_rate=[80, 80], **active), TODAY).level == "notice"
    assert assess(series(spo2=[90], **active), TODAY).level == "notice"
    assert assess(series(resting_heart_rate=[80], spo2=[90], **active), TODAY).level == "attention"

    logged = assess(series(resting_heart_rate=[80]), TODAY, vigorous_days={TODAY})
    assert (logged.level, logged.context) == (None, ("logged_vigorous_activity",))
    long_ago = {TODAY - timedelta(days=5)}
    assert assess(series(resting_heart_rate=[80]), TODAY, vigorous_days=long_ago).level == "notice"
    without = assess(series(resting_heart_rate=[80], **active), TODAY, use_context=False)
    assert (without.level, without.context) == ("notice", ())


def test_logged_symptoms_raise_the_level():
    result = assess(series(resting_heart_rate=[80]), TODAY, symptom_days={TODAY})
    assert (result.level, result.context) == ("attention", ("logged_symptoms",))
    assert assess(series(), TODAY, symptom_days={TODAY}).level is None  # symptoms alone: nothing


def test_a_young_baseline_cannot_support_the_highest_level():
    changes = {"resting_heart_rate": [80, 80], "hrv_sdnn": [25, 25]}
    young = assess(series(history_days=10, **changes), TODAY)
    assert young.level == "attention"
    assert "fewer than 14 days" in young.steps[-1]
    assert assess(series(history_days=5, **changes), TODAY).level is None  # no baseline yet


def test_partial_days_are_never_judged():
    data = series(resting_heart_rate=[80])
    data["resting_heart_rate"][TODAY] = Day(80, ok=False)
    assert assess(data, TODAY).level is None


def test_later_days_never_change_an_earlier_result():
    data = series(resting_heart_rate=[80], hrv_sdnn=[25])
    before = assess(data, TODAY)
    for metric in data:
        for ahead in range(1, 6):
            data[metric][TODAY + timedelta(days=ahead)] = Day(999)
    assert assess(data, TODAY) == before


def test_every_signal_carries_the_numbers_it_was_judged_against():
    result = assess(series(resting_heart_rate=[80, 80]), TODAY)
    [signal] = result.signals
    assert (signal.metric, signal.value, signal.median, signal.days_in_a_row) == (
        "resting_heart_rate",
        80,
        60,
        2,
    )
    assert signal.low < 60 < signal.high < 80 and signal.z > 2 and signal.baseline_days == 20
    text = explain.message(result)
    assert "Your resting heart rate was 80 bpm, above your usual range of" in text
    assert "for 2 days in a row" in text
    assert explain.title(result) == "Resting heart rate above your usual range"


@pytest.mark.parametrize("metric", UNUSUAL)
def test_the_wording_never_diagnoses(metric):
    result = assess(series(**{metric: [UNUSUAL[metric], UNUSUAL[metric]]}), TODAY)
    text = explain.message(result).lower()
    assert "not a diagnosis" in text
    for word in ("you have", "disease", "infection", "you should take", "normal range"):
        assert word not in text


def test_the_comparison_methods():
    data = series(resting_heart_rate=[80], spo2=[90])
    assert engine.fixed_limits(data, TODAY) == ["spo2"]  # 80 bpm is under the fixed limit of 100
    assert [s.metric for s in engine.personal_baseline(data, TODAY)] == [
        "resting_heart_rate",
        "spo2",
    ]
    assert engine.fixed_limits(series(), TODAY) == []
