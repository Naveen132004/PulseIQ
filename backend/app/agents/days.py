"""Checks that a reading quoted for a day really belongs to that day. No model is involved.

It reads the days a draft names ("yesterday", "30 December", "on Monday"), ties each reading with a
unit to the day written next to it, and looks that pair up in what the tools returned. When it is
unsure which day is meant, the draft is stopped and the model is asked to write it more clearly.
"""

import json
import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from app.schemas.health import UNITS

_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
_WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
_WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7}
_MONTH = (
    r"(?P<{0}>jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|"
    r"sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b\.?"
)
# Not "30 December, 2050 steps".
_YEAR = r"(?:,?\s+(?P<{0}>20\d{{2}})\b(?!\s*(?:steps|ms|ml|kcal)))?"
_DATE = re.compile(
    r"\b(?:"
    r"(?P<iso>\d{4}-\d{2}-\d{2})"
    r"|(?:(?P<first>\d{1,2})(?:st|nd|rd|th)?\s*(?P<link>to|-|and|until|&)\s*)?"
    r"(?P<d1>\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?"
    + _MONTH.format("m1")
    + _YEAR.format("y1")
    + r"|"
    + _MONTH.format("m2")
    + r"\s+(?P<d2>\d{1,2})(?:st|nd|rd|th)?\b"
    + _YEAR.format("y2")
    + r"|(?P<before>(?:the\s+)?day before yesterday)|(?P<today>today)|(?P<yesterday>yesterday)"
    r"|(?P<night>last night)|(?P<ago>\d{1,2}|two|three|four|five|six|seven)\s+days\s+ago"
    r"|(?P<earlier>(?:the\s+)?(?:day\s+before|previous\s+day))"
    r"|(?P<later>(?:the\s+)?(?:next|following)\s+day|the\s+day\s+after)"
    r"|(?P<last>last\s+)?(?P<weekday>" + "|".join(_WEEKDAYS) + r")"
    r")(?!\w)",
    re.IGNORECASE,
)
_MARK = re.compile(r"«(\d+)»")
# "between «0» and «1»" is every day from one to the other; "«0» and «1»" is either of them.
_SPAN = re.compile(
    r"(?:\b(between|from)\s+)?«(\d+)»,?\s*(to|-|until|through|and|&)\s+«(\d+)»", re.I
)
_WEEKDAY_WITH_DATE = re.compile(r"«(\d+)»,?\s*\(?«(\d+)»\)?")

_COMMA_IN_NUMBER = re.compile(r"(?<=\d),(?=\d{2,3}\b)")
_NUMBER = r"(?<![\w.])(\d+(?:\.\d+)?)"
_READING = re.compile(
    r"(?:" + _NUMBER + r"\s?(?:to|-|and)\s?)?" + _NUMBER + r"\s?"
    r"(bpm|ms|%|steps|breaths|kcal|calories|ml|millilit(?:re|er)s?|lit(?:re|er)s?)(?![a-z])",
    re.IGNORECASE,
)
_DURATION = re.compile(
    _NUMBER + r"\s?(?:hours?|hrs?|h)\b(?:,?\s*(?:and\s+)?(\d+)\s?(?:minutes?|mins?|m)\b)?"
    r"|" + _NUMBER + r"\s?(?:minutes?|mins?)\b",
    re.IGNORECASE,
)
_UNIT = {"calories": "kcal", "breaths": "breaths/min"}
_LIFESTYLE = {
    "water_ml": "ml",
    "calories": "kcal",
    "activity_minutes": "min",
    "sleep_minutes": "min",
}
_USUAL = re.compile(r"\b(usual(ly)?|range|normal(ly)?|typical(ly)?)\b", re.IGNORECASE)
_TOLD = re.compile(r"\byou (said|mentioned|told|wrote|asked|measured)\b", re.IGNORECASE)
_ADVICE = re.compile(r"\b(try|aim|goal|target|could|recommended)\b", re.IGNORECASE)
_SENTENCE = re.compile(r"(?<=[.!?])\s+|\n")
_CLAUSE = re.compile(
    r"[,;]\s+|(?<!\d)\s+and\s+|\s+(?:but|while|whereas|versus|than|then|compared (?:with|to))\s+",
    re.IGNORECASE,
)

Days = frozenset[date]


def without_commas(text: str) -> str:
    """ "8,432 steps" and "1,00,000 steps" as plain numbers."""
    return _COMMA_IN_NUMBER.sub("", text)


@dataclass(frozen=True)
class Fact:
    day: date
    unit: str
    value: float
    usual: bool = False  # an end of the usual range, not a reading


def facts(outputs: list[str]) -> list[Fact]:
    """Every number with a day and a unit in the tool results."""
    return [fact for output in outputs for fact in _walk(json.loads(output), None, None)]


def _walk(item: Any, day: date | None, unit: str | None) -> Iterator[Fact]:
    if isinstance(item, list):
        for part in item:
            yield from _walk(part, day, unit)
    if not isinstance(item, dict):
        return
    unit = UNITS.get(str(item.get("metric")), unit)
    if isinstance(item.get("day"), str):
        day = date.fromisoformat(item["day"][:10])
    for key, value in item.items():
        if isinstance(value, (list, dict)):
            yield from _walk(value, day, unit)
        elif day and isinstance(value, (int, float)) and not isinstance(value, bool):
            if key in _LIFESTYLE:
                yield Fact(day, _LIFESTYLE[key], value)
            elif unit and key == "value":
                yield Fact(day, unit, value)
            elif unit and key in ("usual_low", "usual_high", "low", "high"):
                yield Fact(day, unit, value, usual=True)


def _on(year: str | None, month: str, day: str, today: date) -> Days:
    number = _MONTHS.index(month[:3].lower()) + 1
    try:
        if year:
            return frozenset({date(int(year), number, int(day))})
        found = date(today.year, number, int(day))
        # Without a year, the last time that day came round.
        return frozenset({found if found <= today else date(today.year - 1, number, int(day))})
    except ValueError:
        return frozenset()


def _between(one: Days, other: Days) -> Days:
    if not one or not other:
        return one | other
    first, last = min(one), max(other)
    return frozenset(first + timedelta(days=n) for n in range(min((last - first).days, 366) + 1))


def _meant(match: re.Match[str], today: date, previous: Days) -> Days:
    """The day a phrase means. Empty when it can't be known, which supports no reading."""
    part = match.groupdict()

    def back(*days: int) -> Days:
        return frozenset(today - timedelta(days=n) for n in days)

    if part["iso"]:
        try:
            return frozenset({date.fromisoformat(part["iso"])})
        except ValueError:
            return frozenset()
    if part["d1"]:
        last = _on(part["y1"], part["m1"], part["d1"], today)
        if not part["first"]:
            return last
        first = _on(part["y1"], part["m1"], part["first"], today)
        return first | last if part["link"].lower() in ("and", "&") else _between(first, last)
    if part["d2"]:
        return _on(part["y2"], part["m2"], part["d2"], today)
    if part["weekday"]:
        ago = (today.weekday() - _WEEKDAYS.index(part["weekday"].lower())) % 7
        return back(ago, ago + 7) if part["last"] or ago == 0 else back(ago)
    if part["ago"]:
        return back(_WORDS.get(part["ago"].lower()) or int(part["ago"]))
    if part["earlier"] or part["later"]:
        step = timedelta(days=-1 if part["earlier"] else 1)
        return frozenset(day + step for day in previous)
    return (
        back(2)
        if part["before"]
        else back(1)
        if part["yesterday"]
        else (back(0, 1) if part["night"] else back(0))
    )


def _mark_days(text: str, today: date) -> tuple[str, list[Days]]:
    """Replaces each day in the text with «n», and returns what each n means."""
    days: list[Days] = []

    def mark(meaning: Days) -> str:
        days.append(meaning)
        return f"«{len(days) - 1}»"

    def span(match: re.Match[str]) -> str:
        one, other = days[int(match[2])], days[int(match[4])]
        either = match[3].lower() in ("and", "&") and not match[1]
        return mark(one | other if either else _between(one, other))

    def same_day(match: re.Match[str]) -> str:
        # "Monday, 28 December": both must agree, otherwise no reading is supported.
        return mark(days[int(match[1])] & days[int(match[2])])

    text = _DATE.sub(lambda m: mark(_meant(m, today, days[-1] if days else frozenset())), text)
    return _SPAN.sub(span, _WEEKDAY_WITH_DATE.sub(same_day, text)), days


def _quoted(clause: str) -> Iterator[tuple[int, str, float, float]]:
    """Position, unit, value and allowed rounding of each reading in a clause."""
    for match in _READING.finditer(clause):
        unit = match[3].lower()
        for text in filter(None, (match[1], match[2])):
            value = float(text)
            if unit.startswith("lit"):
                yield match.start(), "ml", value * 1000, 50
            else:
                unit = "ml" if unit.startswith("millilit") else _UNIT.get(unit, unit)
                yield match.start(), unit, value, 0.5 if value >= 10 else 0.05
    for match in _DURATION.finditer(clause):
        if match[3]:
            yield match.start(), "min", float(match[3]), 0.5
        elif match[2]:
            yield match.start(), "min", float(match[1]) * 60 + float(match[2]), 1
        else:
            yield match.start(), "min", float(match[1]) * 60, 3 if "." in match[1] else 30


def wrong_day(answer: str, outputs: list[str], today: date) -> bool:
    """Whether the answer gives a reading for a day that the tools did not return for that day."""
    known = facts(outputs)
    text, meanings = _mark_days(without_commas(answer).replace("\u2013", "-"), today)
    heading: str | None = None  # a day written on its own, for the lines below it
    for sentence in _SENTENCE.split(text):
        if not sentence.strip():
            heading = None
            continue
        if _TOLD.search(sentence):
            continue  # repeating what the patient wrote, not reporting a stored reading
        marks = _MARK.findall(sentence)
        current = None if marks else heading
        for clause in _CLAUSE.split(sentence):
            here = [(m.start(), m[1]) for m in _MARK.finditer(clause)]
            about_range = bool(_USUAL.search(clause))
            advice = bool(_ADVICE.search(clause))
            for at, unit, value, margin in _quoted(clause):
                if advice and unit in ("min", "ml", "steps"):
                    continue  # "aim for 30 minutes of walking today" is not a reading
                before = [mark for start, mark in here if start < at]
                after = [mark for start, mark in here if start > at]
                # A day in the same clause first, then the last one named, then the next one.
                named = before[-1:] or after[:1] or ([current] if current else marks[:1])
                if named and not any(
                    fact.unit == unit
                    and abs(fact.value - value) <= margin
                    and (about_range if fact.usual else fact.day in meanings[int(named[0])])
                    for fact in known
                ):
                    return True
            if here:
                current = here[-1][1]
        if marks:
            heading = None if next(_quoted(sentence), None) else marks[-1]
    return False
