"""Daily goals, and general suggestions made by fixed rules. No language model takes part.

A suggestion always shows the person's own numbers that led to it. Anything a doctor limited is
left alone, and with a health condition on the profile PulseIQ uses only goals the person set,
never its general guides. Women's health records are not read here.
"""

import re
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import (
    Alert,
    Allergy,
    DailySummary,
    LifestyleLog,
    MedicalCondition,
    Symptom,
    WellnessSettings,
)
from app.schemas.health import Suggestion, Suggestions, WellnessIn, WellnessOut

# Common general guides for healthy adults. They are not medical advice, and a doctor's
# instruction always comes first.
WATER_GUIDE_ML = 2000
ACTIVITY_GUIDE_WEEK = 150  # minutes of moderate activity
SLEEP_GUIDE_MINUTES = 420
WEEK = 7
MIN_DAYS = 3  # fewer logged days say nothing about a habit
NEARLY = 0.8  # of a goal: close enough to say nothing
UNWELL_DAYS = 3
STRONG_SYMPTOM = 4

# Food groups by the words people write for an allergy, in a meal or on their profile.
GROUPS = {
    "milk": ("milk", "dairy", "lactose", "curd", "paneer", "cheese", "ghee", "butter", "yogurt"),
    "egg": ("egg", "omelette", "omelet"),
    "fish": ("fish", "salmon", "tuna"),
    "shellfish": ("shellfish", "prawn", "shrimp", "crab", "lobster", "seafood"),
    "peanut": ("peanut", "groundnut"),
    "nut": ("nut", "almond", "cashew", "walnut", "pistachio", "hazelnut"),
    "soy": ("soy", "soya", "tofu"),
    "gluten": ("gluten", "wheat", "roti", "chapati", "bread", "pasta", "maida"),
    "legume": ("legume", "lentil", "dal", "chickpea", "chana", "rajma", "bean", "gram"),
    "meat": ("meat", "chicken", "mutton", "beef", "pork"),
    "sesame": ("sesame", "til"),
}
NOT_FOOD = (
    "penicillin", "amoxicillin", "sulfa", "aspirin", "ibuprofen", "antibiotic", "dust", "pollen",
    "latex", "mould", "mold", "fur", "cat", "dog", "bee", "insect", "nickel", "perfume",
)  # fmt: skip
FILLER = ("and", "or", "all", "the", "products", "product", "allergy", "tree", "fresh", "cow")
NOT_EATEN = {
    "vegan": {"milk", "egg", "fish", "meat", "shellfish"},
    "vegetarian": {"egg", "fish", "meat", "shellfish"},
    "eggetarian": {"fish", "meat", "shellfish"},
    "pescatarian": {"meat"},
}
PROTEIN_FOODS = (
    ("dal or beans", "legume"),
    ("curd or paneer", "milk"),
    ("eggs", "egg"),
    ("fish", "fish"),
    ("chicken", "meat"),
    ("tofu", "soy"),
)


@dataclass(frozen=True, slots=True)
class Limits:
    """What is known about the person that a suggestion has to respect."""

    allergies: tuple[str, ...]
    has_condition: bool


def settings(db: Session, patient_id: uuid.UUID) -> WellnessOut:
    row = db.get(WellnessSettings, patient_id)
    return WellnessOut.model_validate(row) if row else WellnessOut()


def save(db: Session, patient_id: uuid.UUID, data: WellnessIn) -> WellnessOut:
    values = data.model_dump() | {"limited_by_doctor": sorted(set(data.limited_by_doctor))}
    db.execute(
        insert(WellnessSettings)
        .values(patient_id=patient_id, **values)
        .on_conflict_do_update(index_elements=["patient_id"], set_=values)
    )
    db.commit()
    db.expire_all()
    return settings(db, patient_id)


def limits(db: Session, patient_id: uuid.UUID) -> Limits:
    allergies = select(Allergy.substance).where(Allergy.patient_id == patient_id)
    condition = select(MedicalCondition.id).where(
        MedicalCondition.patient_id == patient_id, MedicalCondition.status == "active"
    )
    return Limits(tuple(db.scalars(allergies)), db.scalar(condition.limit(1)) is not None)


def water_goal(chosen: WellnessOut, known: Limits) -> int | None:
    """Their own goal, or the general guide when nothing speaks against it."""
    if chosen.water_ml:
        return chosen.water_ml
    if known.has_condition or "fluids" in chosen.limited_by_doctor:
        return None
    return WATER_GUIDE_ML


def _words(text: str) -> list[str]:
    return re.findall(r"[^\W\d_]+", text.lower())


def _is(written: str, word: str) -> bool:
    return written in (word, f"{word}s", f"{word}es")


def _groups(substance: str) -> set[str] | None:
    """Food groups an allergy covers. Empty for something that isn't food.

    None when any word isn't known, because a wrong guess here could suggest the very food.
    """
    found = set()
    for written in _words(substance):
        groups = {g for g, words in GROUPS.items() if any(_is(written, w) for w in words)}
        known = groups or any(_is(written, word) for word in (*NOT_FOOD, *FILLER))
        if not known:
            return None
        found |= groups
    return found


def allergy_notes(meals: list[LifestyleLog], known: Limits) -> list[str]:
    """Only compares words. A meal that isn't mentioned here is not thereby safe."""
    notes = []
    for meal in meals:
        for substance in known.allergies:
            groups = {g for g, words in GROUPS.items() if set(words) & set(_words(substance))}
            groups |= _groups(substance) or set()
            words = {w for group in groups for w in GROUPS[group]} | set(_words(substance))
            words -= set(FILLER)
            if any(
                _is(written, word) or (len(word) > 3 and written.startswith(word))
                for written in _words(meal.label or "")
                for word in words
            ):
                notes.append(
                    f'"{meal.label}" may contain {substance}, which is on your allergy list.'
                )
    return notes


def _protein_examples(chosen: WellnessOut, known: Limits) -> tuple[list[str], str | None]:
    """Foods that fit the diet and the allergies, or the reason for giving none."""
    avoid = set(NOT_EATEN.get(chosen.diet or "", ()))
    for substance in known.allergies:
        groups = _groups(substance)
        if groups is None:
            return (
                [],
                f'Food examples: "{substance}" on your allergy list isn\'t one PulseIQ knows.',
            )
        avoid |= groups
    return [name for name, group in PROTEIN_FOODS if group not in avoid][:3], None


def _hours(minutes: float) -> str:
    whole = round(minutes)
    return f"{whole // 60} h {whole % 60} min"


def suggestions(db: Session, patient_id: uuid.UUID, today: date) -> Suggestions:
    chosen = settings(db, patient_id)
    if not chosen.suggestions:
        return Suggestions(on=False, items=[], left_out=[])
    known = limits(db, patient_id)
    limited = set(chosen.limited_by_doctor)
    first, last = today - timedelta(days=WEEK), today - timedelta(days=1)  # today isn't over

    logged: dict[str, dict[date, float]] = {}
    for log in db.scalars(
        select(LifestyleLog).where(
            LifestyleLog.patient_id == patient_id, LifestyleLog.local_day.between(first, last)
        )
    ):
        kind, amount = ("protein", log.protein_g) if log.kind == "meal" else (log.kind, log.amount)
        if amount is not None:
            days = logged.setdefault(kind, {})
            days[log.local_day] = days.get(log.local_day, 0) + amount
    measured = db.execute(
        select(DailySummary.metric, DailySummary.day, DailySummary.value).where(
            DailySummary.patient_id == patient_id,
            DailySummary.metric.in_(("sleep", "exercise_minutes")),
            DailySummary.quality == "ok",
            DailySummary.day.between(first, last),
        )
    )
    for metric, day, value in measured:
        days = logged.setdefault("sleep" if metric == "sleep" else "activity", {})
        days[day] = max(days.get(day, 0), value)  # the same night or walk may be in both

    def enough(kind: str) -> dict[date, float]:
        found = logged.get(kind, {})
        return found if len(found) >= MIN_DAYS else {}

    items: list[Suggestion] = []
    left_out: list[str] = []
    for what, name in (("fluids", "Water"), ("exercise", "Activity"), ("food", "Food")):
        if what in limited:
            left_out.append(f"{name}: you said your doctor gave you a limit. Follow that.")
    if known.has_condition:
        left_out.append(
            "General guides: your profile has a health condition, so only goals you set are used."
        )

    goal = water_goal(chosen, known)
    if goal and "fluids" not in limited and (days := enough("water")):
        average = sum(days.values()) / len(days)
        if average < NEARLY * goal:
            items.append(
                Suggestion(
                    kind="water",
                    title="Drink a little more water",
                    text="A glass with each meal is an easy way to add some.",
                    because=f"You logged {average:,.0f} ml a day on {len(days)} of the last 7 "
                    f"days. Your goal is {goal:,} ml.",
                )
            )

    weekly = chosen.activity_minutes * WEEK if chosen.activity_minutes else None
    if weekly is None and not known.has_condition:
        weekly = ACTIVITY_GUIDE_WEEK
    if weekly and "exercise" not in limited and (days := enough("activity")):
        done = sum(days.values())
        if _unwell(db, patient_id, today):
            left_out.append(
                "Activity: you had a strong symptom or an important alert in the last few days. "
                "Rest, and ask a doctor if it goes on."
            )
        elif done < NEARLY * weekly:
            items.append(
                Suggestion(
                    kind="activity",
                    title="Add a short walk",
                    text="Ten minutes after a meal counts. Stop if you feel unwell.",
                    because=f"You had {done:.0f} active minutes in the last 7 days. "
                    f"{'Your goal' if chosen.activity_minutes else 'A general guide'} is "
                    f"{weekly} a week.",
                )
            )

    if days := enough("sleep"):
        average = sum(days.values()) / len(days)
        target = chosen.sleep_minutes or SLEEP_GUIDE_MINUTES
        if average < target - 15:
            items.append(
                Suggestion(
                    kind="sleep",
                    title="Go to bed a little earlier",
                    text="Try the same bedtime each night, with screens away before it.",
                    because=f"You slept {_hours(average)} a night on {len(days)} of the last 7 "
                    f"nights. {'Your goal' if chosen.sleep_minutes else 'A general guide'} is "
                    f"{_hours(target)}.",
                )
            )

    if chosen.protein_g and "food" not in limited and (days := enough("protein")):
        average = sum(days.values()) / len(days)
        if average < NEARLY * chosen.protein_g:
            foods, reason = _protein_examples(chosen, known)
            if known.has_condition:
                foods, reason = [], None
            if reason:
                left_out.append(reason)
            items.append(
                Suggestion(
                    kind="food",
                    title="A little more protein would meet your goal",
                    text=f"For example {', '.join(foods)}."
                    if foods
                    else "Choose foods you know are safe for you.",
                    because=f"You logged {average:.0f} g a day on {len(days)} of the last 7 days. "
                    f"Your goal is {chosen.protein_g} g.",
                )
            )
    return Suggestions(on=True, items=items, left_out=left_out)


def _unwell(db: Session, patient_id: uuid.UUID, today: date) -> bool:
    symptom = select(Symptom.id).where(
        Symptom.patient_id == patient_id,
        Symptom.severity >= STRONG_SYMPTOM,
        Symptom.onset_at >= datetime.now(UTC) - timedelta(days=UNWELL_DAYS),
    )
    alert = select(Alert.id).where(
        Alert.patient_id == patient_id,
        Alert.level == "important",
        Alert.day >= today - timedelta(days=UNWELL_DAYS),
    )
    return any(db.scalar(query.limit(1)) is not None for query in (symptom, alert))
