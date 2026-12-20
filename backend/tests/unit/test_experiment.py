from datetime import timedelta

from research.experiment import START, Event, Person, episodes, score, summarise


def day(n: int):
    return START + timedelta(days=n)


def test_scoring_counts_events_and_alerts_not_days():
    person = Person(
        series={},
        events=[
            Event("combined", day(40), 3, 4, real=True),
            Event("sleep_loss", day(60), 2, 2, real=True),
            Event("after_exercise", day(80), 1, 3, real=False),
        ],
    )
    alerts = [day(41), day(42), day(43), day(50), day(80)]  # one hit, one stray, one explained
    assert len(episodes(alerts)) == 3
    counts = score(person, alerts)
    assert (counts["events"], counts["detected"], counts["alerts"], counts["true_alerts"]) == (
        2,
        1,
        3,
        1,
    )
    assert (counts["explained_flagged"], counts["delay_sum"]) == (1, 1)
    assert (counts["detected_4"], counts["detected_2"]) == (1, 0)
    result = summarise([counts])
    assert (result["precision"], result["recall"], result["f1"]) == (0.333, 0.5, 0.4)


def test_no_alerts_gives_no_precision_rather_than_a_made_up_one():
    person = Person(series={}, events=[Event("combined", day(40), 3, 4, real=True)])
    result = summarise([score(person, [])])
    assert (result["precision"], result["recall"], result["f1"]) == (None, 0, None)
