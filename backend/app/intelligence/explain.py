"""Turns an assessment into words. Fixed templates only: no model writes or changes this text."""

from app.intelligence.engine import Assessment, Signal
from app.intelligence.forest import Opinion

LABELS = {
    "resting_heart_rate": "resting heart rate",
    "hrv_sdnn": "heart rate variability",
    "respiratory_rate": "breathing rate",
    "spo2": "blood oxygen",
    "sleep": "sleep",
    "steps": "steps",
}
UNITS = {"resting_heart_rate": " bpm", "hrv_sdnn": " ms", "respiratory_rate": " breaths/min"}
CONTEXT = {
    "more_steps_than_usual": "You walked more than usual around this day.",
    "logged_vigorous_activity": "You logged vigorous activity around this day.",
    "logged_symptoms": "You also logged symptoms around this day.",
}
ACTIVITY = ("more_steps_than_usual", "logged_vigorous_activity")
CLOSING = {
    "notice": "This is for your awareness only. It is not a diagnosis.",
    "attention": (
        "This is not a diagnosis, and PulseIQ can't tell the cause. "
        "If you feel unwell, consider talking to a doctor."
    ),
    "important": (
        "This is not a diagnosis, and PulseIQ can't tell the cause. If you feel unwell, contact a "
        "doctor. In an emergency, call 112."
    ),
}


def amount(metric: str, value: float) -> str:
    if metric == "sleep":
        minutes = round(value)
        return f"{minutes // 60} h {minutes % 60} min"
    if metric == "spo2":
        return f"{value:.1f}%"
    digits = 1 if metric == "respiratory_rate" else 0
    return f"{value:.{digits}f}{UNITS[metric]}"


def _sentence(signal: Signal) -> str:
    side = "above" if signal.z > 0 else "below"
    low, high = amount(signal.metric, signal.low), amount(signal.metric, signal.high)
    text = (
        f"Your {LABELS[signal.metric]} was {amount(signal.metric, signal.value)}, {side} your "
        f"usual range of {low} to {high}"
    )
    if signal.days_in_a_row >= 2:
        text += f", for {signal.days_in_a_row} days in a row"
    return text + "."


def title(result: Assessment) -> str:
    if len(result.signals) == 1:
        signal = result.signals[0]
        side = "above" if signal.z > 0 else "below"
        return f"{LABELS[signal.metric].capitalize()} {side} your usual range"
    return f"{len(result.signals)} readings outside your usual range"


def message(result: Assessment) -> str:
    assert result.level is not None  # noqa: S101
    parts = [_sentence(signal) for signal in result.signals]
    parts += [CONTEXT[code] for code in result.context]
    if any(code in ACTIVITY for code in result.context) and any(
        "explained" in step for step in result.steps
    ):
        parts.append("Activity often explains a change like this, so it was given a lower level.")
    return " ".join([*parts, CLOSING[result.level]])


def model_only(opinion: Opinion) -> str:
    """For a day on which only the machine learning model found something."""
    parts = [
        f"{LABELS.get(part.metric, part.metric)} "
        f"({'above' if part.distance > 0 else 'below'} your usual)"
        for part in opinion.parts[:3]
    ]
    return (
        f"Taken together, the readings that day stood out from the {opinion.learned_from} earlier "
        f"days the model learned from, mostly because of {', '.join(parts)}. The fixed rules did "
        f"not raise an alert. {CLOSING['notice']}"
    )
