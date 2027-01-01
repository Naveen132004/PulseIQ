"""Explains one day: what changed, how far to trust it, and what else was on record.

Only fixed rules and templates. No model writes this text, and nothing here is a diagnosis. The
level comes from the same engine as the alerts. Background from the health profile is shown beside
it and never changes it, because no experiment here has shown that it should.
"""

import uuid
from datetime import date, timedelta
from statistics import mean

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.intelligence import engine, explain
from app.models import (
    DailySummary,
    LifestyleLog,
    MedicalCondition,
    Medication,
    Symptom,
)
from app.schemas.health import UNITS, Metric
from app.schemas.insights import Background, Change, Insights, Reliability, WeekChange
from app.services import alerts, baselines, patients
from app.services.directory import IST

NEW_MEDICINE_DAYS = 14
SYMPTOM_DAYS = 2
WEEK = 7
MIN_WEEK_DAYS = 3
MIN_WEEK_PERCENT = 5
MIN_HEART_SAMPLES = 100
Rows = dict[str, dict[date, DailySummary]]


def reliability(row: DailySummary, usual: baselines.Baseline) -> Reliability:
    """Reasons a reader should be careful, in plain words."""
    reasons = []
    if row.by_hand:
        reasons.append("It includes a reading typed in by hand.")
    if row.metric == "heart_rate" and row.samples < MIN_HEART_SAMPLES:
        reasons.append(f"It is built from only {row.samples} readings that day.")
    if row.metric == "spo2" and row.samples < 3:
        number = "one reading" if row.samples == 1 else "two readings"
        reasons.append(f"It is built from {number}. Wrist sensors can misread when they move.")
    if usual.days_used < engine.ESTABLISHED_DAYS:
        reasons.append(f"Your usual range is based on only {usual.days_used} earlier days.")
    return Reliability(level="limited" if reasons else "good", reasons=reasons)


def _newest_complete(db: Session, patient_id: uuid.UUID) -> date | None:
    query = select(func.max(DailySummary.day)).where(
        DailySummary.patient_id == patient_id, DailySummary.quality == "ok"
    )
    return db.scalar(query)


def _rows(db: Session, patient_id: uuid.UUID, day: date) -> Rows:
    """Everything needed to judge one day and the week it ends."""
    rows: Rows = {}
    first = day - timedelta(days=max(alerts.DAYS_BEFORE, WEEK + baselines.WINDOW_DAYS))
    query = select(DailySummary).where(
        DailySummary.patient_id == patient_id, DailySummary.day.between(first, day)
    )
    for row in db.scalars(query):
        rows.setdefault(row.metric, {})[row.day] = row
    return rows


def _usual(days: dict[date, DailySummary], day: date) -> baselines.Baseline | None:
    return baselines.baseline(((d, r.value) for d, r in days.items() if r.quality == "ok"), day)


def for_day(db: Session, patient_id: uuid.UUID, day: date | None = None) -> Insights:
    """The given day, or the newest day that is complete."""
    day = day or _newest_complete(db, patient_id)
    if day is None:
        return Insights(
            day=None,
            level=None,
            summary="There are no complete days of readings yet.",
            changes=[],
            steady=[],
            learning=[],
            context=[],
            background=[],
            steps=[],
            week=[],
        )
    rows = _rows(db, patient_id, day)
    series = {
        metric: {when: engine.Day(row.value, row.quality == "ok") for when, row in days.items()}
        for metric, days in rows.items()
    }
    result = alerts.assess_day(db, patient_id, series, day)
    streaks = {signal.metric: signal.days_in_a_row for signal in result.signals}
    changes: list[Change] = []
    steady: list[Metric] = []
    learning: list[Metric] = []
    for metric in Metric:
        row = rows.get(metric, {}).get(day)
        if row is None or row.quality != "ok":
            continue
        usual = _usual(rows[metric], day)
        where = baselines.position(row.value, usual)
        if usual is None:
            learning.append(metric)
        elif where not in ("above", "below"):
            steady.append(metric)
        else:
            changes.append(
                Change(
                    metric=metric,
                    unit=UNITS[metric],
                    value=row.value,
                    median=usual.median,
                    low=usual.low,
                    high=usual.high,
                    direction=where,
                    days_in_a_row=streaks.get(metric),
                    raises_alerts=metric in streaks,
                    reliability=reliability(row, usual),
                )
            )
    changes.sort(key=lambda change: not change.raises_alerts)
    return Insights(
        day=day,
        level=result.level,
        summary=_summary(len(changes), len(steady), len(learning)),
        changes=changes,
        steady=steady,
        learning=learning,
        context=[explain.CONTEXT[code] for code in result.context],
        background=_background(db, patient_id, rows, day),
        steps=list(result.steps),
        week=_week(rows, day),
    )


def _summary(changed: int, steady: int, learning: int) -> str:
    if changed:
        was = "reading was" if changed == 1 else "readings were"
        return f"{changed} {was} outside your usual range."
    if steady:
        return "Everything that could be compared was within your usual range."
    if learning:
        return (
            f"PulseIQ is still learning what is usual for you. It needs {baselines.MIN_DAYS} "
            "complete days of a reading first."
        )
    return "There are no complete readings for this day."


def _named(names: list[str]) -> str:
    shown = ", ".join(names[:5])
    return f"{shown} and {len(names) - 5} more" if len(names) > 5 else shown


def _background(db: Session, patient_id: uuid.UUID, rows: Rows, day: date) -> list[Background]:
    found: list[Background] = []

    def add(kind: str, text: str) -> None:
        found.append(Background(kind=kind, text=text))

    for symptom in patients.list_items(db, Symptom, patient_id):
        onset = symptom.onset_at.astimezone(IST).date()
        if day - timedelta(days=SYMPTOM_DAYS) <= onset <= day:
            add("symptom", f"You logged {symptom.name}, {symptom.severity} of 5, on {onset:%d %b}.")

    current = []
    for medicine in patients.list_items(db, Medication, patient_id):
        start, end = medicine.start_date, medicine.end_date
        if start and day - timedelta(days=NEW_MEDICINE_DAYS) <= start <= day:
            add("medication", f"You started {medicine.name} on {start:%d %b}.")
        elif end and day - timedelta(days=NEW_MEDICINE_DAYS) <= end < day:
            add("medication", f"You stopped {medicine.name} on {end:%d %b}.")
        elif (start is None or start <= day) and (end is None or end >= day):
            current.append(medicine.name)
    if current:
        add("medication", f"Medicines on your list that day: {_named(current)}.")
    conditions = [
        condition.name
        for condition in patients.list_items(db, MedicalCondition, patient_id)
        if condition.status == "active"
    ]
    if conditions:
        add("condition", f"Conditions in your health profile: {_named(conditions)}.")

    night = rows.get("sleep", {}).get(day)
    if night and night.quality == "ok":
        usual = _usual(rows["sleep"], day)
        slept = explain.amount("sleep", night.value)
        where = baselines.position(night.value, usual)
        compared = f", {where} your usual range" if where in ("above", "below") else ""
        add("sleep", f"You slept {slept} the night before{compared}.")

    logs = db.scalars(
        select(LifestyleLog).where(
            LifestyleLog.patient_id == patient_id, LifestyleLog.local_day == day
        )
    ).all()
    totals = {
        kind: sum(log.amount or 0 for log in logs if log.kind == kind)
        for kind in ("water", "activity")
    }
    if totals["activity"]:
        add("activity", f"You logged {totals['activity']:.0f} minutes of activity.")
    if totals["water"]:
        add("water", f"You logged {totals['water']:.0f} ml of water.")
    if meals := [log for log in logs if log.kind == "meal"]:
        energy = sum(log.amount or 0 for log in meals)
        number = "1 meal" if len(meals) == 1 else f"{len(meals)} meals"
        add("meals", f"You logged {number}" + (f", {energy:.0f} kcal." if energy else "."))
    return found


def _week(rows: Rows, day: date) -> list[WeekChange]:
    """The last 7 days against the 28 before them, for readings that moved by 5% or more."""
    found = []
    first = day - timedelta(days=WEEK - 1)
    for metric in Metric:
        days = rows.get(metric, {})
        now = [r.value for d, r in days.items() if r.quality == "ok" and first <= d <= day]
        start = first - timedelta(days=baselines.WINDOW_DAYS)
        before = [r.value for d, r in days.items() if r.quality == "ok" and start <= d < first]
        if len(now) < MIN_WEEK_DAYS or len(before) < baselines.MIN_DAYS or not mean(before):
            continue
        percent = (mean(now) - mean(before)) / mean(before) * 100
        if abs(percent) >= MIN_WEEK_PERCENT:
            found.append(
                WeekChange(
                    metric=metric,
                    unit=UNITS[metric],
                    this_week=mean(now),
                    earlier=mean(before),
                    percent=round(percent, 1),
                    days=len(now),
                )
            )
    return found
