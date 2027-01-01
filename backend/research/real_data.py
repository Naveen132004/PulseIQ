"""Replays the three monitoring methods on real wearable data: LifeSnaps (Fitbit Sense, 71 adults).

    python -m research.real_data < ../datasets/raw/lifesnaps/daily.csv    # --json for numbers

The rules below were written down before the first run, and the engine was not changed for it.

LifeSnaps has no labels for health events, so an alert on an untouched day can't be called false:
it may be a real change in that person. Two things are therefore measured separately.

1. Untouched data: how often each method alerts on ordinary recorded life.
2. Injected data: the same kinds of event as research.experiment, added to the real readings. How
   many are noticed, beside how many of the same dates alert when nothing is added (chance).

A method that alerts more often also notices more, so methods are compared at the same alert rate:
the baseline method's limit is raised until it alerts as rarely as the proposed method does.

- People: at least 35 days of resting heart rate, and at least 14 days that can be judged.
- Judged days: from day 36 after the first reading, with at least one signal that has a baseline.
- Readings: the app's own limits and partial-day rules. Zero means "not recorded" in this file.
- Size of an event: multiples of the person's own spread (1.4826 x median absolute deviation).
- Placement: random, only where the changed signals were recorded and had a baseline, so this
  measures the methods and not gaps in wearing the watch. Repeated REPEATS times per person.
"""

import argparse
import csv
import json
import math
import random
import sys
from collections.abc import Iterable
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
from statistics import mean, median
from typing import Any

from app.intelligence import engine
from app.intelligence.engine import Day
from app.services import baselines
from app.services.measurements import RANGES, SLEEP_MINUTES
from research.experiment import KINDS, MAGNITUDES, Event, episodes, wilcoxon

SEED = 20261231
WARM_UP = 35
MIN_JUDGED = 14
REPEATS = 10
BOOTSTRAP = 2000
VIGOROUS_MINUTES = 30
Z = 2.0
SWEEP = tuple(round(1.5 + 0.25 * step, 2) for step in range(15))  # 1.5 to 5.0
COLUMNS = {
    "resting_heart_rate": "resting_hr",
    "hrv_sdnn": "rmssd",  # Fitbit reports RMSSD, not SDNN: fine against the person's own range only
    "respiratory_rate": "full_sleep_breathing_rate",
    "spo2": "spo2",
    "sleep": "minutesAsleep",
    "steps": "steps",
}
NAMES = {"hrv_sdnn": "heart rate variability", "spo2": "blood oxygen"}
BASELINE = "B personal baseline"
PROPOSED = "P proposed (attention or higher)"
NO_CONTEXT = "P proposed, without context"
NOTICE = "P proposed (notice or higher)"
FIXED = "T fixed limits"
LOGGED = "P proposed, also told of vigorous exercise"

type Series = dict[str, dict[date, Day]]
type Person = tuple[Series, frozenset[date]]


def read(lines: Iterable[str]) -> list[Person]:
    """Everyone with enough resting heart rate, without IDs."""
    people: dict[str, tuple[Series, set[date]]] = {}
    for row in csv.DictReader(lines):
        series, vigorous = people.setdefault(row["id"], ({m: {} for m in COLUMNS}, set()))
        day = date.fromisoformat(row["date"][:10])
        for metric, column in COLUMNS.items():
            value = float(row[column] or "nan")
            if math.isnan(value) or value <= 0:
                continue
            low, high = RANGES.get(metric, (0, math.inf))
            if metric not in ("steps", "sleep") and not low <= value <= high:
                continue
            ok = metric != "sleep" or SLEEP_MINUTES[0] <= value <= SLEEP_MINUTES[1]
            series[metric][day] = Day(value, ok)
        if float(row["very_active_minutes"] or 0) >= VIGOROUS_MINUTES:
            vigorous.add(day)
    return [
        (series, frozenset(vigorous))
        for series, vigorous in people.values()
        if len(series["resting_heart_rate"]) >= WARM_UP and len(judged_days(series)) >= MIN_JUDGED
    ]


def _comparable(series: Series, metric: str, day: date) -> bool:
    point = series[metric].get(day)
    if point is None or not point.ok:
        return False
    history = [(when, d.value) for when, d in series[metric].items() if d.ok]
    return baselines.baseline(history, day) is not None


def judged_days(series: Series) -> list[date]:
    start = min(series["resting_heart_rate"]) + timedelta(days=WARM_UP)
    days = sorted({day for metric in engine.CONCERN for day in series[metric] if day >= start})
    return [day for day in days if any(_comparable(series, m, day) for m in engine.CONCERN)]


def spread(series: Series, metric: str) -> float:
    values = [d.value for d in series[metric].values() if d.ok]
    middle = median(values)
    return baselines.MAD_TO_SD * median(abs(v - middle) for v in values)


def inject(series: Series, days: list[date], rng: random.Random) -> tuple[Series, list[Event]]:
    """A copy with events added to the real readings, 8 to 13 days apart."""
    changed = {metric: dict(points) for metric, points in series.items()}
    judged = set(days)
    events = []
    day, last = days[0] + timedelta(days=rng.randrange(5)), days[-1]
    while day <= last:
        possible = []
        for kind, (_, length, metrics) in KINDS.items():
            span = [day + timedelta(days=n) for n in range(length)]
            fits = all(d in judged and _comparable(series, m, d) for d in span for m in metrics)
            before = day - timedelta(days=1)
            if fits and (kind != "after_exercise" or _comparable(series, "steps", before)):
                possible.append(kind)
        if not possible:
            day += timedelta(days=1)
            continue
        kind = rng.choice(possible)
        real, length, metrics = KINDS[kind]
        magnitude = rng.choice(MAGNITUDES)
        events.append(Event(kind, day, length, magnitude, real))
        if kind == "after_exercise":
            usual = median(d.value for d in series["steps"].values())
            changed["steps"][day - timedelta(days=1)] = Day(usual * rng.uniform(2.6, 3.2))
        for n in range(length):
            when = day + timedelta(days=n)
            for metric in metrics:
                shift = magnitude * spread(series, metric) * engine.CONCERN[metric]
                changed[metric][when] = Day(max(series[metric][when].value + shift, 1.0))
        day += timedelta(days=length + 8 + rng.randrange(6))
    return changed, events


def alerts(
    series: Series, vigorous: frozenset[date], days: list[date], z: float
) -> dict[str, set[date]]:
    """The days each method alerts on."""
    found: dict[str, set[date]] = {
        name: set() for name in (FIXED, BASELINE, NO_CONTEXT, PROPOSED, NOTICE, LOGGED)
    }
    for day in days:
        if engine.fixed_limits(series, day):
            found[FIXED].add(day)
        plain = engine.assess(series, day, z_limit=z, use_context=False)
        if plain.level is None:
            continue
        found[BASELINE].add(day)
        if plain.level != "notice":
            found[NO_CONTEXT].add(day)
        level = engine.assess(series, day, z_limit=z).level
        if level:
            found[NOTICE].add(day)
        if level in ("attention", "important"):
            found[PROPOSED].add(day)
        told = engine.assess(series, day, z_limit=z, vigorous_days=vigorous).level
        if told in ("attention", "important"):
            found[LOGGED].add(day)
    return found


type Counts = dict[str, float]


def count(events: list[Event], after: set[date], before: set[date]) -> Counts:
    """`before` is the alerts on the same person with nothing injected."""
    total: Counts = dict.fromkeys(
        ["events", "hit", "chance", "explained", "explained_hit", "explained_chance", "delay"]
        + [f"{name}_{m}" for name in ("events", "hit") for m in MAGNITUDES],
        0,
    )
    for event in events:
        hit = [day for day in after if event.covers(day)]
        chance = any(event.covers(day) for day in before)
        if not event.real:
            total["explained"] += 1
            total["explained_hit"] += bool(hit)
            total["explained_chance"] += chance
            continue
        total["events"] += 1
        total["hit"] += bool(hit)
        total["chance"] += chance
        total[f"events_{event.magnitude}"] += 1
        total[f"hit_{event.magnitude}"] += bool(hit)
        if hit:
            total["delay"] += (min(hit) - event.start).days
    return total


def replay(job: tuple[int, Person]) -> dict[str, dict[str, Counts]]:
    """One person: {z: {method: counts}}, the counts summed over the repeats."""
    index, (series, vigorous) = job
    days = judged_days(series)
    rng = random.Random(SEED + index)  # noqa: S311 - a simulation, not security
    versions = [inject(series, days, rng) for _ in range(REPEATS)]
    result: dict[str, dict[str, Counts]] = {}
    for z in SWEEP:
        before = alerts(series, vigorous, days, z)
        rows: dict[str, Counts] = {}
        for changed, events in versions:
            for name, after in alerts(changed, vigorous, days, z).items():
                counts = count(events, after, before[name])
                kept = rows.setdefault(name, dict.fromkeys(counts, 0))
                for key, value in counts.items():
                    kept[key] += value
        for name, row in rows.items():
            row["weeks"] = len(days) / 7
            row["alerts"] = len(episodes(list(before[name])))
        result[str(z)] = rows
    return result


def _ratio(top: float, bottom: float) -> float | None:
    return round(top / bottom, 3) if bottom else None


def summarise(rows: list[Counts]) -> dict[str, float | None]:
    total = {key: sum(row[key] for row in rows) for key in rows[0]}
    summary = {
        "alerts_per_user_week": _ratio(total["alerts"], total["weeks"]),
        "recall": _ratio(total["hit"], total["events"]),
        "chance": _ratio(total["chance"], total["events"]),
        "explained_flagged": _ratio(total["explained_hit"], total["explained"]),
        "explained_chance": _ratio(total["explained_chance"], total["explained"]),
        "delay": _ratio(total["delay"], total["hit"]),
    }
    for m in MAGNITUDES:
        summary[f"recall_{m}"] = _ratio(total[f"hit_{m}"], total[f"events_{m}"])
    return summary


def interval(rows: list[Counts], key: str) -> list[float]:
    """95% bootstrap interval over people."""
    rng = random.Random(SEED)  # noqa: S311
    values = sorted(
        value
        for _ in range(BOOTSTRAP)
        if (value := summarise([rng.choice(rows) for _ in rows])[key]) is not None
    )
    return [values[int(0.025 * len(values))], values[int(0.975 * len(values)) - 1]]


def matched_limit(rate: float, by_limit: dict[float, float]) -> float:
    """The limit whose alert rate is closest to `rate`."""
    return min(by_limit, key=lambda z: abs(by_limit[z] - rate))


def difference(first: list[Counts], second: list[Counts], key: str) -> dict[str, object]:
    """`first` minus `second` with a bootstrap interval over the same people."""
    rng = random.Random(SEED)  # noqa: S311
    pairs = list(zip(first, second, strict=True))
    gap = lambda some: (  # noqa: E731
        (summarise([a for a, _ in some])[key] or 0) - (summarise([b for _, b in some])[key] or 0)
    )
    values = sorted(gap([rng.choice(pairs) for _ in pairs]) for _ in range(BOOTSTRAP))
    return {
        "difference": round(gap(pairs), 3),
        "ci": [
            round(values[int(0.025 * len(values))], 3),
            round(values[int(0.975 * len(values)) - 1], 3),
        ],
    }


def run(people: list[Person]) -> dict[str, Any]:
    with ProcessPoolExecutor(max_workers=6) as pool:
        replayed = list(pool.map(replay, enumerate(people)))
    rows = lambda z, name: [person[str(z)][name] for person in replayed]  # noqa: E731
    main = {}
    for name in replayed[0][str(Z)]:
        main[name] = dict(summarise(rows(Z, name))) | {
            f"{key}_ci": interval(rows(Z, name), key) for key in ("alerts_per_user_week", "recall")
        }
    sweep = {
        name: {z: summarise(rows(z, name)) for z in SWEEP}
        for name in (BASELINE, NO_CONTEXT, PROPOSED)
    }
    rate = sweep[PROPOSED][Z]["alerts_per_user_week"] or 0
    limit = matched_limit(
        rate, {z: row["alerts_per_user_week"] or 0 for z, row in sweep[BASELINE].items()}
    )
    per_person = lambda some: [row["alerts"] / row["weeks"] for row in some]  # noqa: E731
    found = lambda some: [row["hit"] / row["events"] if row["events"] else 0 for row in some]  # noqa: E731
    baseline, matched, proposed = rows(Z, BASELINE), rows(limit, BASELINE), rows(Z, PROPOSED)
    return {
        "seed": SEED,
        "engine": engine.VERSION,
        "people": len(people),
        "person_weeks": round(sum(row["weeks"] for row in proposed)),
        "median_judged_days": median(row["weeks"] * 7 for row in proposed),
        "people_with": {m: sum(len(series[m]) >= WARM_UP for series, _ in people) for m in COLUMNS},
        "events": sum(row["events"] for row in proposed),
        "explained": sum(row["explained"] for row in proposed),
        "events_per_person": round(mean(row["events"] for row in proposed) / REPEATS, 1),
        "main": main,
        "sweep": sweep,
        "same_setting": {
            "alerts": wilcoxon(per_person(proposed), per_person(baseline)),
            "recall": wilcoxon(found(proposed), found(baseline)),
        },
        "matched": {
            "limit": limit,
            "baseline": summarise(matched),
            "proposed": summarise(proposed),
            "alerts": difference(proposed, matched, "alerts_per_user_week"),
            "recall": difference(proposed, matched, "recall"),
            "explained": difference(proposed, matched, "explained_flagged"),
            "recall_test": wilcoxon(found(proposed), found(matched)),
        },
    }


def markdown(report: dict[str, Any]) -> str:
    main, matched = report["main"], report["matched"]
    ci = lambda pair: f"{pair[0]} to {pair[1]}"  # noqa: E731
    p = lambda test: "< 0.001" if test["p"] < 0.001 else f"{test['p']:.3f}"  # noqa: E731
    lines = [
        "# Experiment: real wearable data with injected events",
        "",
        "Produced by `python -m research.real_data`. Do not edit by hand.",
        "",
        "Data: LifeSnaps version 4, Yfantidou et al., *Scientific Data* 9, 663 (2022), "
        "[doi:10.1038/s41597-022-01764-x](https://doi.org/10.1038/s41597-022-01764-x), "
        "[CC BY 4.0](https://zenodo.org/records/7229547). Fitbit Sense readings of real adults, "
        "anonymised by its authors. Only totals over all people are shown here.",
        "",
        f"- Seed {report['seed']}, engine `{report['engine']}`, unchanged from the first "
        "experiment. The rules were written in the script before its first run.",
        f"- {report['people']} of 71 people had enough data: {report['person_weeks']} person-weeks "
        f"judged, a median of {report['median_judged_days']:.0f} days each.",
        "- People with at least 35 days of each signal: "
        + ", ".join(
            f"{NAMES.get(m, m.replace('_', ' '))} {n}" for m, n in report["people_with"].items()
        )
        + ".",
        f"- {report['events']} injected events that should raise an alert and "
        f"{report['explained']} after-exercise events that should not, over {REPEATS} random "
        "placements per person.",
        "",
        "**These people have no health labels.** An alert on an untouched day may be a real "
        "change, so it is counted as an alert, not as a false alert, and precision is not given.",
        "",
        "## At the default setting (z = 2)",
        "",
        "Chance is the share of the same dates that alert when nothing is injected.",
        "",
        "| Method | Alerts per user-week on untouched data (95% CI) | Injected events found "
        "(95% CI) | Chance | After-exercise events flagged | Chance | Mean delay (days) |",
        "|---|---|---|---|---|---|---|",
    ]
    for name, row in main.items():
        lines.append(
            f"| {name} | {row['alerts_per_user_week']} ({ci(row['alerts_per_user_week_ci'])}) | "
            f"{row['recall']} ({ci(row['recall_ci'])}) | {row['chance']} | "
            f"{row['explained_flagged']} | {row['explained_chance']} | {row['delay']} |"
        )
    same = report["same_setting"]
    lines += [
        "",
        "Proposed against personal baseline, paired Wilcoxon over people: fewer alerts "
        f"(p {p(same['alerts'])}) and fewer injected events found (p {p(same['recall'])}).",
        "",
        "## At the same alert rate",
        "",
        "A method that alerts more often also finds more. Here the baseline method's limit is "
        f"raised to z = {matched['limit']}, where it alerts about as rarely as the proposed "
        "method at z = 2.",
        "",
        "| | Personal baseline | Proposed | Difference (95% CI) |",
        "|---|---|---|---|",
    ]
    for title, key, gap in (
        ("Alerts per user-week, untouched data", "alerts_per_user_week", "alerts"),
        ("Injected events found", "recall", "recall"),
        ("After-exercise events flagged", "explained_flagged", "explained"),
        ("Mean delay (days)", "delay", None),
    ):
        change = f"{matched[gap]['difference']} ({ci(matched[gap]['ci'])})" if gap else ""
        lines.append(
            f"| {title} | {matched['baseline'][key]} | {matched['proposed'][key]} | {change} |"
        )
    lines += [
        "",
        f"Injected events found, paired Wilcoxon over people: p {p(matched['recall_test'])}.",
        "",
        "## Injected events found, by size (z = 2)",
        "",
        "Size is in units of the person's own spread. Small changes are expected to be missed.",
        "",
        "| Method | " + " | ".join(f"x{m}" for m in MAGNITUDES) + " |",
        "|---|" + "---|" * len(MAGNITUDES),
    ]
    for name, row in main.items():
        lines.append(
            f"| {name} | " + " | ".join(str(row[f"recall_{m}"]) for m in MAGNITUDES) + " |"
        )
    lines += [
        "",
        "## Across settings",
        "",
        "| Method | z | Alerts per user-week | Injected events found | Chance | "
        "After-exercise events flagged |",
        "|---|---|---|---|---|---|",
    ]
    for name, by_limit in report["sweep"].items():
        for z, row in by_limit.items():
            if z * 2 == int(z * 2):
                lines.append(
                    f"| {name} | {z} | {row['alerts_per_user_week']} | {row['recall']} | "
                    f"{row['chance']} | {row['explained_flagged']} |"
                )
    plain, proposed, told = main[NO_CONTEXT], main[PROPOSED], main[LOGGED]
    lines += [
        "",
        "## What this shows",
        "",
        "- **Waiting for agreement or a second day helps on real data too.** At the same alert "
        "rate, the proposed method found more of the injected events than the personal baseline.",
        "- **Exercise context did little on ordinary recorded life.** It changed the alert rate "
        f"on untouched data from {plain['alerts_per_user_week']} to "
        f"{proposed['alerts_per_user_week']} per user-week, and events found from "
        f"{plain['recall']} to {proposed['recall']}. Its clear gain is on the injected "
        f"after-exercise events ({plain['explained_flagged']} to "
        f"{proposed['explained_flagged']} flagged), which were built to look like what it checks.",
        f"- **Telling the engine about days with {VIGOROUS_MINUTES} or more vigorous minutes cost "
        f"more than it gave:** events found fell to {told['recall']}, with "
        f"{told['alerts_per_user_week']} alerts per user-week. A likely reason, not tested here, "
        "is that frequent exercise then explains away too many changes.",
        "",
        "## Limits of this result",
        "",
        "- The readings are real, but the events are not. Nothing here is evidence about "
        "detecting illness.",
        "- The same author wrote the events and the engine. Every injected event that should "
        "alert lasts two or three days, which suits a method that waits for a second day; a "
        "one-day event would favour the baseline method.",
        "- Events were placed only where readings and a baseline existed. In daily use, days "
        "without the watch would be missed as well.",
        "- Alerts already present in a person's data can fall on an injected event. The chance "
        "columns show how often.",
        "- The people are few, wore one device model and are not a sample of India. Many have no "
        "heart rate variability, breathing rate or blood oxygen.",
        "- Fitbit gives heart rate variability as RMSSD, not SDNN as Apple does. That does not "
        "matter against a person's own range, but the fixed limit for it is not comparable, so "
        "the fixed-limits row is a rough reference only.",
        "- The event script uses the person's whole record to set the size of an event. The "
        "engine never sees later days.",
        '- Permitted wording: "found X of the deviations injected into real wearable data, at Y '
        'alerts per user-week". Not permitted: "detects illness".',
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    as_json = parser.parse_args().json
    report = run(read(sys.stdin))
    print(json.dumps(report, indent=1) if as_json else markdown(report))
