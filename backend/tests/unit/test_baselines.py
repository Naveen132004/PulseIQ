from datetime import date, timedelta

from app.services.baselines import MIN_DAYS, WINDOW_DAYS, baseline, position

DAY = date(2026, 11, 1)


def history(values: list[float], end: date = DAY) -> list[tuple[date, float]]:
    """`values` on the days just before `end`, oldest first."""
    return [(end - timedelta(days=len(values) - i), v) for i, v in enumerate(values)]


def test_no_range_until_there_are_enough_days():
    assert baseline(history([60] * (MIN_DAYS - 1)), DAY) is None
    assert baseline(history([60] * MIN_DAYS), DAY) is not None


def test_the_day_itself_and_later_days_never_change_the_range():
    past = history([58, 60, 61, 59, 62, 60, 63, 57, 60, 61])
    expected = baseline(past, DAY)
    for offset in range(5):
        later = [(DAY + timedelta(days=offset), 500.0)]
        assert baseline(past + later, DAY) == expected


def test_only_the_last_four_weeks_count():
    old = [(DAY - timedelta(days=WINDOW_DAYS + 1 + i), 200.0) for i in range(20)]
    recent = history([60] * 10)
    assert baseline(old + recent, DAY) == baseline(recent, DAY)
    assert baseline(old, DAY) is None


def test_one_odd_day_does_not_move_the_range():
    steady = baseline(history([60, 61, 59, 60, 62, 60, 61, 59, 60, 60]), DAY)
    with_spike = baseline(history([60, 61, 59, 60, 62, 60, 61, 59, 60, 140]), DAY)
    assert steady and with_spike
    assert with_spike.median == steady.median
    assert with_spike.high < 70


def test_a_perfectly_steady_week_still_has_a_width():
    usual = baseline(history([60] * 10), DAY)
    assert usual and (usual.low, usual.median, usual.high, usual.days_used) == (56.4, 60, 63.6, 10)
    assert [position(v, usual) for v in (50, 60, 70)] == ["below", "within", "above"]
    assert position(60, None) is None
