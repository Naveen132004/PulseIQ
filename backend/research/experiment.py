"""Compares the three monitoring methods on synthetic people with injected events.

    python -m research.experiment            # prints the report as Markdown
    python -m research.experiment --json     # the same numbers as JSON

Everything is generated from one seed, so the report can be reproduced exactly. The people are
synthetic: these numbers say how the methods treat *injected deviations in simulated data*. They
say nothing about detecting illness in real people.
"""

import argparse
import json
import random
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta

from app.intelligence import engine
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


def make_person(rng: random.Random) -> Person:
    usual = {m: rng.gauss(mu, sd) for m, (mu, sd, *_) in PEOPLE.items()}
    series: dict[str, dict[date, Day]] = {m: {} for m in PEOPLE}
    for offset in range(DAYS):
        day = START + timedelta(days=offset)
        for metric, (_, _, noise, lowest, highest) in PEOPLE.items():
            if rng.random() >= MISSING:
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


def run() -> dict[str, object]:
    rng = random.Random(SEED)  # noqa: S311 - a simulation, not security
    people = [make_person(rng) for _ in range(USERS)]
    judged = [START + timedelta(days=offset) for offset in range(WARM_UP, DAYS)]
    results: dict[str, object] = {}
    for z in (1.5, 2.0, 2.5, 3.0):
        for name, method in methods(z).items():
            if name.startswith("T") and z != 2.0:
                continue  # fixed limits have no z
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
    }


def _cell(value: object) -> str:
    return "n/a" if value is None else str(value)


def markdown(report: dict[str, object]) -> str:
    results: dict[str, dict[str, object]] = report["results"]  # type: ignore[assignment]
    lines = [
        "# Week 4 experiment: synthetic people with injected events",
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
