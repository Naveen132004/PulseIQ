"""Compares the four monitoring methods on synthetic people with injected events.

    python -m research.experiment            # prints the report as Markdown
    python -m research.experiment --json     # the same numbers as JSON

Everything is generated from one seed, so the report can be reproduced exactly. The people are
synthetic: these numbers say how the methods treat *injected deviations in simulated data*. They
say nothing about detecting illness in real people.
"""

import argparse
import json
import math
import random
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from functools import cached_property

from app.intelligence import engine, forest
from app.intelligence.engine import Day

SEED = 20261220
USERS = 40
DAYS = 120
WARM_UP = 35  # no events before a baseline can be established
START = date(2026, 1, 1)
MISSING = 0.05
MAGNITUDES = (2, 3, 4, 6)  # size of an injected change, in units of the person's daily noise
BOOTSTRAP = 1000

# metric: (mean across people, spread across people, day-to-day noise, lowest, highest)
PEOPLE = {
    "resting_heart_rate": (62, 7, 2.0, 40, 110),
    "hrv_sdnn": (50, 14, 5.0, 12, 150),
    "respiratory_rate": (14.5, 1.5, 0.5, 8, 30),
    "spo2": (97, 0.7, 0.5, 85, 100),
    "sleep": (420, 40, 35, 120, 720),
    "steps": (7000, 2000, 1800, 300, 40000),
}
# kind of event: (should it alert, days it lasts, metrics changed)
KINDS = {
    "combined": (True, 3, ("resting_heart_rate", "hrv_sdnn", "respiratory_rate")),
    "sustained_heart_rate": (True, 3, ("resting_heart_rate",)),
    "sleep_loss": (True, 2, ("sleep",)),
    "after_exercise": (False, 1, ("resting_heart_rate", "hrv_sdnn")),
}


@dataclass(frozen=True)
class Event:
    kind: str
    start: date
    days: int
    magnitude: int
    real: bool  # True when an alert is wanted

    def covers(self, day: date, grace: int = 1) -> bool:
        return self.start <= day <= self.start + timedelta(days=self.days - 1 + grace)


@dataclass
class Person:
    series: dict[str, dict[date, Day]]
    events: list[Event]

    @cached_property
    def watcher(self) -> forest.Watcher:
        return forest.Watcher(self.series)


def make_person(rng: random.Random, missing: float = MISSING, faults: float = 0.0) -> Person:
    """`faults` is the share of readings replaced by a far-out value from a day the device
    recorded only partly. Such days are marked as not usable, as the import marks them."""
    usual = {m: rng.gauss(mu, sd) for m, (mu, sd, *_) in PEOPLE.items()}
    series: dict[str, dict[date, Day]] = {m: {} for m in PEOPLE}
    for offset in range(DAYS):
        day = START + timedelta(days=offset)
        for metric, (_, _, noise, lowest, highest) in PEOPLE.items():
            if faults and metric in engine.CONCERN and rng.random() < faults:
                off = usual[metric] + rng.uniform(4, 8) * noise * engine.CONCERN[metric]
                series[metric][day] = Day(min(max(off, lowest), highest), ok=False)
            elif rng.random() >= missing:
                value = usual[metric] + rng.gauss(0, noise)
                series[metric][day] = Day(min(max(value, lowest), highest))
    events = []
    offset = WARM_UP + rng.randrange(5)
    while offset < DAYS - 6:
        kind = rng.choice(list(KINDS))
        real, length, metrics = KINDS[kind]
        magnitude = rng.choice(MAGNITUDES)
        start = START + timedelta(days=offset)
        events.append(Event(kind, start, length, magnitude, real))
        if kind == "after_exercise":  # a very active day, then next-day heart changes
            series["steps"][start - timedelta(days=1)] = Day(usual["steps"] * rng.uniform(2.6, 3.2))
        for back in range(length):
            day = start + timedelta(days=back)
            for metric in metrics:
                noise = PEOPLE[metric][2]
                shift = magnitude * noise * engine.CONCERN[metric]
                series[metric][day] = Day(usual[metric] + shift + rng.gauss(0, noise))
        offset += length + 8 + rng.randrange(6)
    return Person(series, events)


Method = Callable[[Person, date], bool]
RANK = {None: 0, "notice": 1, "attention": 2, "important": 3}


def learned(person: Person, day: date) -> bool:
    """Method M: an isolation forest trained on the person's own earlier days."""
    opinion = person.watcher.judge(day)
    return opinion is not None and opinion.unusual


def methods(z: float) -> dict[str, Method]:
    def proposed(minimum: int, context: bool = True) -> Method:
        return lambda p, day: (
            RANK[engine.assess(p.series, day, z_limit=z, use_context=context).level] >= minimum
        )

    return {
        "T fixed limits": lambda p, day: bool(engine.fixed_limits(p.series, day)),
        "B personal baseline": lambda p, day: bool(engine.personal_baseline(p.series, day, z)),
        "P proposed, without context": proposed(2, context=False),
        "P proposed (attention or higher)": proposed(2),
        "P proposed (notice or higher)": proposed(1),
        "M isolation forest (machine learning)": learned,
        "P (attention or higher) or M": lambda p, day: proposed(2)(p, day) or learned(p, day),
        "P (notice or higher) and M": lambda p, day: proposed(1)(p, day) and learned(p, day),
    }


def episodes(days: list[date]) -> list[list[date]]:
    """Alert days that follow each other count as one alert."""
    grouped: list[list[date]] = []
    for day in sorted(days):
        if grouped and (day - grouped[-1][-1]).days == 1:
            grouped[-1].append(day)
        else:
            grouped.append([day])
    return grouped


def score(person: Person, alert_days: list[date]) -> dict[str, float]:
    """Event-level counts for one person."""
    real = [e for e in person.events if e.real]
    explained = [e for e in person.events if not e.real]
    found = episodes(alert_days)
    hit = lambda event: any(event.covers(day) for day in alert_days)  # noqa: E731
    true_alerts = sum(any(e.covers(d) for e in real for d in group) for group in found)
    delays = [min((d - e.start).days for d in alert_days if e.covers(d)) for e in real if hit(e)]
    counts: dict[str, float] = {
        "events": len(real),
        "detected": sum(hit(e) for e in real),
        "alerts": len(found),
        "true_alerts": true_alerts,
        "explained": len(explained),
        "explained_flagged": sum(hit(e) for e in explained),
        "delay_sum": sum(delays),
    }
    for magnitude in MAGNITUDES:
        sized = [e for e in real if e.magnitude == magnitude]
        counts[f"events_{magnitude}"] = len(sized)
        counts[f"detected_{magnitude}"] = sum(hit(e) for e in sized)
    return counts


def _ratio(top: float, bottom: float) -> float | None:
    return round(top / bottom, 3) if bottom else None


def summarise(per_person: list[dict[str, float]]) -> dict[str, float | None]:
    total = {key: sum(p[key] for p in per_person) for key in per_person[0]}
    weeks = len(per_person) * (DAYS - WARM_UP) / 7
    precision = _ratio(total["true_alerts"], total["alerts"])
    recall = _ratio(total["detected"], total["events"])
    f1 = _ratio(2 * precision * recall, precision + recall) if precision and recall else None
    summary = {
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "false_alerts_per_user_week": round((total["alerts"] - total["true_alerts"]) / weeks, 3),
        "explained_events_flagged": _ratio(total["explained_flagged"], total["explained"]),
        "mean_delay_days": _ratio(total["delay_sum"], total["detected"]),
    }
    for magnitude in MAGNITUDES:
        summary[f"recall_at_{magnitude}"] = _ratio(
            total[f"detected_{magnitude}"], total[f"events_{magnitude}"]
        )
    return summary


def interval(per_person: list[dict[str, float]], key: str, rng: random.Random) -> list[float]:
    """95% bootstrap interval over people."""
    values = []
    for _ in range(BOOTSTRAP):
        sample = [rng.choice(per_person) for _ in per_person]
        value = summarise(sample)[key]
        if value is not None:
            values.append(value)
    values.sort()
    return [values[int(0.025 * len(values))], values[int(0.975 * len(values)) - 1]]


def _f1(counts: dict[str, float]) -> float:
    if not counts["alerts"] or not counts["events"] or not counts["detected"]:
        return 0.0
    precision = counts["true_alerts"] / counts["alerts"]
    recall = counts["detected"] / counts["events"]
    return 2 * precision * recall / (precision + recall)


def wilcoxon(first: list[float], second: list[float]) -> dict[str, float | int | None]:
    """Paired Wilcoxon signed-rank test, two-sided, normal approximation with tie correction."""
    differences = [a - b for a, b in zip(first, second, strict=True) if a != b]
    n = len(differences)
    if n < 10:
        return {"pairs_that_differ": n, "w_plus": None, "p": None}
    ordered = sorted(differences, key=abs)
    ranks = [0.0] * n
    ties = 0.0
    start = 0
    while start < n:
        stop = start
        while stop + 1 < n and abs(ordered[stop + 1]) == abs(ordered[start]):
            stop += 1
        for index in range(start, stop + 1):
            ranks[index] = (start + stop) / 2 + 1
        size = stop - start + 1
        ties += size**3 - size
        start = stop + 1
    w_plus = sum(rank for rank, value in zip(ranks, ordered, strict=True) if value > 0)
    mean = n * (n + 1) / 4
    spread = math.sqrt(n * (n + 1) * (2 * n + 1) / 24 - ties / 48)
    z = (w_plus - mean) / spread
    return {
        "pairs_that_differ": n,
        "w_plus": round(w_plus, 1),
        "p": math.erfc(abs(z) / math.sqrt(2)),
    }


def _judge(people: list[Person], method: Method) -> list[dict[str, float]]:
    judged = [START + timedelta(days=offset) for offset in range(WARM_UP, DAYS)]
    return [score(person, [day for day in judged if method(person, day)]) for person in people]


def _trusting(person: Person) -> Person:
    """The same person with every reading treated as usable: the engine without its quality gate."""
    series = {m: {d: Day(v.value) for d, v in days.items()} for m, days in person.series.items()}
    return Person(series, person.events)


def extras(people: list[Person]) -> dict[str, object]:
    """Significance of the main comparison, and how the methods cope with worse data."""
    both = methods(2.0)
    baseline, proposed = both["B personal baseline"], both["P proposed (attention or higher)"]
    by_baseline, by_proposed = _judge(people, baseline), _judge(people, proposed)
    by_forest = _judge(people, learned)
    false_alerts = lambda rows: [row["alerts"] - row["true_alerts"] for row in rows]  # noqa: E731
    paired = {
        "false_alerts_per_person": wilcoxon(false_alerts(by_proposed), false_alerts(by_baseline)),
        "recall_per_person": wilcoxon(
            [row["detected"] / row["events"] for row in by_proposed],
            [row["detected"] / row["events"] for row in by_baseline],
        ),
        "f1_per_person": wilcoxon(
            [_f1(row) for row in by_proposed], [_f1(row) for row in by_baseline]
        ),
    }
    against_forest = {
        "false_alerts_per_person": wilcoxon(false_alerts(by_proposed), false_alerts(by_forest)),
        "recall_per_person": wilcoxon(
            [row["detected"] / row["events"] for row in by_proposed],
            [row["detected"] / row["events"] for row in by_forest],
        ),
        "f1_per_person": wilcoxon([_f1(row) for row in by_proposed], [_f1(r) for r in by_forest]),
    }
    missing: dict[str, object] = {}
    for share in (0.0, 0.1, 0.25, 0.5):
        rng = random.Random(SEED + 1)  # noqa: S311 - the same people at every level
        sparse = [make_person(rng, missing=share) for _ in range(USERS)]
        missing[f"{round(share * 100)}%"] = {
            name: summarise(_judge(sparse, method))
            for name, method in (("B personal baseline", baseline), ("P proposed", proposed))
        }
    rng = random.Random(SEED + 2)  # noqa: S311
    faulty = [make_person(rng, faults=0.03) for _ in range(USERS)]
    trusting = [_trusting(person) for person in faulty]
    reliability = {
        "P proposed, using data quality": summarise(_judge(faulty, proposed)),
        "P proposed, ignoring data quality": summarise(_judge(trusting, proposed)),
        "B personal baseline, using data quality": summarise(_judge(faulty, baseline)),
        "B personal baseline, ignoring data quality": summarise(_judge(trusting, baseline)),
    }
    return {
        "paired_tests": paired,
        "paired_tests_forest": against_forest,
        "missing_data": missing,
        "faulty_readings": reliability,
    }


def run() -> dict[str, object]:
    rng = random.Random(SEED)  # noqa: S311 - a simulation, not security
    people = [make_person(rng) for _ in range(USERS)]
    judged = [START + timedelta(days=offset) for offset in range(WARM_UP, DAYS)]
    results: dict[str, object] = {}
    for z in (1.5, 2.0, 2.5, 3.0):
        for name, method in methods(z).items():
            if (name.startswith("T") or " M" in f" {name}") and z != 2.0:
                continue  # fixed limits and the forest have no z
            per_person = [
                score(person, [day for day in judged if method(person, day)]) for person in people
            ]
            row: dict[str, object] = dict(summarise(per_person))
            if z == 2.0:
                boot = random.Random(SEED)  # noqa: S311
                for key in ("precision", "recall", "false_alerts_per_user_week"):
                    row[f"{key}_ci"] = interval(per_person, key, boot)
            results[f"{name} | z={z}"] = row
    events = [e for p in people for e in p.events]
    return {
        "seed": SEED,
        "engine": engine.VERSION,
        "people": USERS,
        "days_each": DAYS,
        "events_that_should_alert": sum(e.real for e in events),
        "events_that_should_not": sum(not e.real for e in events),
        "results": results,
        "extras": extras(people),
    }


def _cell(value: object) -> str:
    return "n/a" if value is None else str(value)


def markdown(report: dict[str, object]) -> str:
    results: dict[str, dict[str, object]] = report["results"]  # type: ignore[assignment]
    lines = [
        "# Experiment: synthetic people with injected events",
        "",
        "Produced by `python -m research.experiment`. Do not edit by hand.",
        "",
        f"- Seed {report['seed']}, engine `{report['engine']}`, {report['people']} synthetic "
        f"people, {report['days_each']} days each.",
        f"- {report['events_that_should_alert']} injected events that should raise an alert and "
        f"{report['events_that_should_not']} after-exercise events that should not.",
        "- An event counts as detected if any alert falls on it or the day after. Alert days in a "
        "row count as one alert.",
        "",
        "## At the default setting (z = 2)",
        "",
        "| Method | Precision (95% CI) | Recall (95% CI) | F1 | False alerts per user-week "
        "(95% CI) | After-exercise events flagged | Mean delay (days) |",
        "|---|---|---|---|---|---|---|",
    ]
    ci = lambda row, key: f"{_cell(row[key])} ({row[key + '_ci'][0]} to {row[key + '_ci'][1]})"  # type: ignore[index]  # noqa: E731
    for name, row in results.items():
        if name.endswith("z=2.0"):
            lines.append(
                f"| {name.split(' | ')[0]} | {ci(row, 'precision')} | {ci(row, 'recall')} | "
                f"{_cell(row['f1'])} | {ci(row, 'false_alerts_per_user_week')} | "
                f"{_cell(row['explained_events_flagged'])} | {_cell(row['mean_delay_days'])} |"
            )
    lines += [
        "",
        "## Recall by the size of the injected change (z = 2)",
        "",
        "Size is in units of the person's own day-to-day noise. Small changes are expected to be "
        "missed.",
        "",
        "| Method | " + " | ".join(f"x{m}" for m in MAGNITUDES) + " |",
        "|---|" + "---|" * len(MAGNITUDES),
    ]
    for name, row in results.items():
        if name.endswith("z=2.0"):
            cells = " | ".join(_cell(row[f"recall_at_{m}"]) for m in MAGNITUDES)
            lines.append(f"| {name.split(' | ')[0]} | {cells} |")
    lines += [
        "",
        "## Across settings",
        "",
        "| Method | z | Precision | Recall | F1 | False alerts per user-week |",
        "|---|---|---|---|---|---|",
    ]
    for name, row in results.items():
        method, z = name.split(" | z=")
        lines.append(
            f"| {method} | {z} | {_cell(row['precision'])} | {_cell(row['recall'])} | "
            f"{_cell(row['f1'])} | {_cell(row['false_alerts_per_user_week'])} |"
        )
    extra: dict[str, dict[str, dict[str, object]]] = report["extras"]  # type: ignore[assignment]
    lines += [
        "",
        "## Is the difference between methods more than chance?",
        "",
        "Paired Wilcoxon signed-rank test over the same people, proposed (attention or higher) "
        "against personal baseline, z = 2, two-sided.",
        "",
        "W+ is the rank sum of the people for whom the proposed method had the higher value: "
        "0 means it was lower for every person who differed. So the proposed method raised "
        "fewer false alerts and had a higher F1, and it also found fewer of the injected events "
        "(lower recall). All three differences are unlikely to be chance in this simulation.",
        "",
        "| Measure per person | People who differ | W+ | p |",
        "|---|---|---|---|",
    ]
    for name, test in extra["paired_tests"].items():
        p = test["p"]
        shown = "n/a" if p is None else ("< 0.001" if p < 0.001 else f"{p:.3f}")  # type: ignore[operator]
        lines.append(
            f"| {name.replace('_', ' ')} | {test['pairs_that_differ']} | {_cell(test['w_plus'])} "
            f"| {shown} |"
        )
    lines += [
        "",
        "The same test, proposed (attention or higher) against the isolation forest. A W+ above "
        "half of the largest possible value favours the proposed method for recall and F1, and "
        "the forest for false alerts.",
        "",
        "| Measure per person | People who differ | W+ | p |",
        "|---|---|---|---|",
    ]
    for name, test in extra["paired_tests_forest"].items():
        p = test["p"]
        shown = "n/a" if p is None else ("< 0.001" if p < 0.001 else f"{p:.3f}")  # type: ignore[operator]
        lines.append(
            f"| {name.replace('_', ' ')} | {test['pairs_that_differ']} | {_cell(test['w_plus'])} "
            f"| {shown} |"
        )
    lines += [
        "",
        "## With days missing",
        "",
        "The same simulated people with a share of all readings removed at random.",
        "",
        "| Readings missing | Method | Precision | Recall | F1 | False alerts per user-week |",
        "|---|---|---|---|---|---|",
    ]
    for share, by_method in extra["missing_data"].items():
        for name, row in by_method.items():  # type: ignore[attr-defined]
            lines.append(
                f"| {share} | {name} | {_cell(row['precision'])} | {_cell(row['recall'])} | "
                f"{_cell(row['f1'])} | {_cell(row['false_alerts_per_user_week'])} |"
            )
    lines += [
        "",
        "## With faulty readings: does the data-quality check matter?",
        "",
        '3% of readings replaced by a far-out value from a partly recorded day. "Using data '
        'quality" skips days marked as partial, as the app does; "ignoring" treats every '
        "reading as good.",
        "",
        "| Method | Precision | Recall | F1 | False alerts per user-week |",
        "|---|---|---|---|---|",
    ]
    for name, row in extra["faulty_readings"].items():
        lines.append(
            f"| {name} | {_cell(row['precision'])} | {_cell(row['recall'])} | {_cell(row['f1'])} "
            f"| {_cell(row['false_alerts_per_user_week'])} |"
        )
    lines += [
        "",
        "## Limits of this result",
        "",
        "- The people are simulated. Real readings have trends, illness, travel and device faults "
        "that this simulation does not have.",
        "- The same author wrote the event generator and the engine, and the injected events "
        "match what the engine was designed to look for. This favours the proposed method. The "
        "engine's settings were fixed before this script was first run and were not tuned on it.",
        "- The proposed method raises fewer alerts by waiting for agreement or a second day, so "
        "it misses more small, short changes than the baseline method does.",
        "- The faulty readings are marked as partial by construction, so the data-quality "
        "comparison shows what the check is worth when it works, not how often it works on "
        "real data.",
        "- The isolation forest knows nothing about exercise or symptoms, and it was not tuned on "
        "these people: its two cut-offs are the usual value from the literature and the person's "
        "own 95th percentile.",
        "- Fixed limits are generic numbers used only for comparison. They are not clinical "
        "guidance.",
        '- Permitted wording: "detected injected deviations in simulated data with precision '
        'X". These numbers are not evidence about detecting illness.',
    ]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    report = run()
    print(json.dumps(report, indent=2) if parser.parse_args().json else markdown(report))
