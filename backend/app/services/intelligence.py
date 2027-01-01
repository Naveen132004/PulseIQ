"""The whole picture behind the alerts: ranges, trust in the data, both opinions and past events."""

import uuid
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.intelligence import engine, explain, forest
from app.models import Alert, DailySummary
from app.schemas.health import UNITS, Metric
from app.schemas.insights import (
    Intelligence,
    MethodCount,
    MetricStanding,
    ModelOpinion,
    ModelPart,
    PastEvent,
)
from app.services import alerts, baselines

JUDGED_DAYS = 30
EVENTS_SHOWN = 20
GOOD_DAYS, FAIR_DAYS = 20, baselines.MIN_DAYS  # of the last 28


def _standing(metric: Metric, rows: list[DailySummary]) -> MetricStanding:
    last = rows[-1]
    usual = baselines.baseline(((r.day, r.value) for r in rows if r.quality == "ok"), last.day)
    window = [row for row in rows if row.day > last.day - timedelta(days=baselines.WINDOW_DAYS)]
    full = sum(row.quality == "ok" for row in window)
    earlier = sum(row.quality == "ok" for row in rows if row.day < last.day)
    young = usual is not None and usual.days_used < engine.ESTABLISHED_DAYS
    return MetricStanding(
        metric=metric,
        unit=UNITS[metric],
        status="learning" if usual is None else "young" if young else "established",
        days_used=usual.days_used if usual else min(earlier, baselines.MIN_DAYS - 1),
        days_needed=baselines.MIN_DAYS,
        low=usual.low if usual else None,
        median=usual.median if usual else None,
        high=usual.high if usual else None,
        latest=last.value,
        latest_day=last.day,
        position=baselines.position(last.value, usual) if last.quality == "ok" else None,
        raises_alerts=metric in engine.CONCERN,
        full_days=full,
        partial_days=len(window) - full,
        missing_days=baselines.WINDOW_DAYS - len(window),
        days_by_hand=sum(row.by_hand for row in window),
        trust="good" if full >= GOOD_DAYS else "fair" if full >= FAIR_DAYS else "low",
    )


def _standings(db: Session, patient_id: uuid.UUID) -> list[MetricStanding]:
    mine = DailySummary.patient_id == patient_id
    newest = (
        select(DailySummary.metric, func.max(DailySummary.day).label("day"))
        .where(mine)
        .group_by(DailySummary.metric)
        .subquery()
    )
    query = (
        select(DailySummary)
        .join(newest, newest.c.metric == DailySummary.metric)
        .where(mine, DailySummary.day >= newest.c.day - baselines.WINDOW_DAYS)
        .order_by(DailySummary.day)
    )
    rows: dict[str, list[DailySummary]] = {}
    for row in db.scalars(query):
        rows.setdefault(row.metric, []).append(row)
    return [_standing(metric, rows[metric]) for metric in Metric if metric in rows]


def _opinion(watcher: forest.Watcher, day: date | None) -> ModelOpinion:
    found = watcher.judge(day) if day else None
    learned = watcher.learned(day) if day else 0
    enough = learned >= forest.MIN_DAYS
    return ModelOpinion(
        status="ready" if found else "not_enough_that_day" if enough else "learning",
        day=day,
        days_learned=learned,
        days_needed=forest.MIN_DAYS,
        score=found.score if found else None,
        needed=found.needed if found else None,
        unusual=found.unusual if found else None,
        parts=[
            ModelPart(metric=Metric(part.metric), distance=part.distance, share=part.share)
            for part in (found.parts if found else ())
        ],
    )


def _has_reading(series: alerts.Series, day: date) -> bool:
    points = (series.get(metric, {}).get(day) for metric in engine.CONCERN)
    return any(point and point.ok for point in points)


def _events(
    db: Session, patient_id: uuid.UUID, opinions: dict[date, forest.Opinion | None]
) -> list[PastEvent]:
    query = select(Alert).where(Alert.patient_id == patient_id)
    found = {
        alert.day: PastEvent.model_validate(
            {
                "day": alert.day,
                "level": alert.level,
                "title": alert.title,
                "explanation": alert.message,
                "model_agrees": opinion.unusual if (opinion := opinions.get(alert.day)) else None,
            }
        )
        for alert in db.scalars(query.order_by(Alert.day.desc()).limit(EVENTS_SHOWN))
    }
    for day, opinion in opinions.items():
        if opinion and opinion.unusual and day not in found:
            found[day] = PastEvent(
                day=day,
                level=None,
                title="An unusual mix of readings",
                explanation=explain.model_only(opinion),
                model_agrees=True,
            )
    return [found[day] for day in sorted(found, reverse=True)][:EVENTS_SHOWN]


def for_patient(db: Session, patient_id: uuid.UUID) -> Intelligence:
    newest = alerts.newest_day(db, patient_id)
    series: alerts.Series = {}
    days: list[date] = []
    if newest:
        before = JUDGED_DAYS + forest.LEARN_FROM_DAYS + baselines.WINDOW_DAYS + 7
        series = alerts.series_since(db, patient_id, newest - timedelta(days=before))
        recent = (newest - timedelta(days=back) for back in range(JUDGED_DAYS))
        days = [day for day in recent if _has_reading(series, day)]
    vigorous, symptoms = alerts.everyday(db, patient_id)
    watcher = forest.Watcher(series)
    opinions = {day: watcher.judge(day) for day in days}
    judged = [opinion for opinion in opinions.values() if opinion]
    contextual = (
        engine.assess(series, day, vigorous_days=vigorous, symptom_days=symptoms) for day in days
    )
    return Intelligence(
        newest_day=days[0] if days else None,
        standings=_standings(db, patient_id),
        model=_opinion(watcher, days[0] if days else None),
        methods=[
            MethodCount(
                method="fixed_limits",
                days_judged=len(days),
                days_flagged=sum(bool(engine.fixed_limits(series, day)) for day in days),
            ),
            MethodCount(
                method="personal_baseline",
                days_judged=len(days),
                days_flagged=sum(bool(engine.personal_baseline(series, day)) for day in days),
            ),
            MethodCount(
                method="context_aware",
                days_judged=len(days),
                days_flagged=sum(a.level in ("attention", "important") for a in contextual),
            ),
            MethodCount(
                method="machine_learning",
                days_judged=len(judged),
                days_flagged=sum(opinion.unusual for opinion in judged),
            ),
        ],
        events=_events(db, patient_id, opinions),
        engine_version=engine.VERSION,
        model_version=forest.VERSION,
    )
