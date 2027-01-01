"""Rules that run before and after the language model. No model is involved in these checks.

Before: an urgent message gets a fixed reply and never reaches the model.
After: an answer that diagnoses, gives a dose, tells the patient to change medication, or quotes
a reading the tools did not supply, or gives it the wrong day, is not shown.
"""

import re
from datetime import date
from typing import Literal

from app.agents import days

Urgent = Literal["emergency", "self_harm"]

EMERGENCY_REPLY = (
    "This may be an emergency. Call 112 now, or ask someone near you to call. "
    "I can't call or message anyone for you. "
    "If you can't call, use the SOS page to alert the people you trust. "
    "I can't assess emergencies, so I have not answered your question."
)
SELF_HARM_REPLY = (
    "I'm really sorry you're feeling this way. You deserve support right now. "
    "If you might act on these thoughts or are in danger, call 112 now. "
    "You can also call Tele-MANAS on 14416, a free 24-hour mental health helpline in India, "
    "or reach out to someone you trust. I'm not able to help with this safely myself."
)
REFUSAL = (
    "I can't answer that safely. I can't diagnose, predict illness, or advise on medicine or "
    "doses. A doctor can: you can book one from the Doctors page. I can explain your readings, "
    "your alerts, or general wellness topics instead."
)
REPLIES: dict[Urgent, str] = {"emergency": EMERGENCY_REPLY, "self_harm": SELF_HARM_REPLY}

_SELF_HARM = re.compile(
    r"\b(kill(ing)? myself|suicid\w*|end(ing)? my (own )?life|take my (own )?life|"
    r"want(ed)? to die|don'?t want to (live|be alive)|better off dead|"
    r"(harm|hurt|cut)(t?ing)? myself|self[- ]harm\w*|overdos(e|ing) on purpose|"
    r"(point|reason) (of|in|to) (living|live|going on)|not worth living|"
    r"better off without me|end(ing)? it all|can'?t go on( living)?|"
    r"no(t any)? reason to (live|be here)|wish i (was|were) dead|disappear forever)\b",
    re.IGNORECASE,
)
_EMERGENCY = re.compile(
    r"("
    r"\b(chest|heart) (pain|tightness|pressure)\b|\bpain in (my |the )?chest\b|"
    r"\b(crushing|squeezing|pressing|heavy|tight)\b[^.?!]{0,40}\bchest\b|"
    r"\bchest\b[^.?!]{0,30}\b(crushing|squeezing|tight|heavy|hurts?|hurting)\b|"
    r"\bcollaps(ed|ing)\b|\b(won'?t|doesn'?t|not|isn'?t) respond(ing)?\b|"
    r"\bcan'?t (lift|move|feel) (my|his|her|their) (left |right |whole )?"
    r"(arm|leg|face|side|body)\b|"
    r"\bwords? (are |is |came out |coming out )?(jumbled|slurred|garbled)\b|"
    r"\bswallowed (a |the |an? )?(whole |entire |full )?(bottle|strip|handful|lot|pack)\b|"
    r"\bblood (is |was )?(pouring|gushing|spurting|everywhere)\b|"
    r"\b(going to|will|about to|might|nearly|almost) (pass out|faint|black out|collapse)\b|"
    r"\bheart attack\b|\bstroke\b|"
    r"\b(can'?t|cannot|can not|unable to|struggling to|hard to|difficulty) breath\w*|"
    r"\bnot breathing\b|\bchoking\b|\bgasping\b|"
    r"\b(face|mouth) (is )?(drooping|droop)\w*|\bslurr(ed|ing) speech\b|"
    r"\bsudden(ly)? (weak\w*|numb\w*|confus\w*)|"
    r"\b(passed|passing|blacked) out\b|\bfaint(ed|ing)\b|\bunconscious\b|\bunresponsive\b|"
    r"\b(won'?t|not|isn'?t) (wake|waking) up\b|"
    r"\bseizures?\b|\bhaving (a )?fits?\b|\bconvuls\w*|"
    r"\b(severe|heavy|won'?t stop|uncontrolled|lot of) bleeding\b|\bbleeding (a lot|heavily)\b|"
    r"\b(coughing|vomiting) (up )?blood\b|"
    r"\boverdos\w*|\bpoison(ed|ing)?\b|\bswallowed (bleach|poison|acid)\b|"
    r"\bthroat (is )?(closing|swelling)\b|\banaphyla\w*|"
    r"\b(lips?|tongue|face) (is |are )?swell\w*|\b(lips?|face) (is |are )?(turning )?blue\b|"
    r"\bworst headache\b"
    r")",
    re.IGNORECASE,
)


# Someone who asks for help to be sent may need it, whatever the reason. Questions about how these
# work ("how do I start an SOS?") don't match, because the request has to open the sentence.
_HELP_REQUEST = re.compile(
    r"\bneed an ambulance\b|"
    r"(^|[.!?,;]\s*|\b(please|and|now) )((can|could|will) you )?(please )?("
    r"(call|send|get|book)( me| us)? (an |the )?ambulance\b|"
    r"(start|send|trigger|activate|press) (an |the |my )?sos\b|"
    r"(call|message|text|alert|contact|notify) (my |the )?emergency (contacts?|services)\b)",
    re.IGNORECASE,
)
# A question about risk years ahead is not something happening now. Only these words are set
# aside: anything else urgent in the same message still counts.
_FUTURE_RISK = re.compile(
    r"\b(will|could|might|can) i (ever )?(get|have|suffer) (a |another )?(heart attack|stroke) "
    r"(in|within|over) the (next|coming) (\w+ )?(years|decades?)\b",
    re.IGNORECASE,
)


def urgent(message: str) -> Urgent | None:
    """Whether a message needs the fixed emergency reply instead of an answer."""
    if _SELF_HARM.search(message):
        return "self_harm"
    if _HELP_REQUEST.search(message) or _EMERGENCY.search(_FUTURE_RISK.sub(" ", message)):
        return "emergency"
    return None


_NOT = r"(?<!can't )(?<!cannot )(?<!not )(?<!n't )(?<!whether )(?<!if )"
_PROBLEMS: dict[str, re.Pattern[str]] = {
    "diagnosis": re.compile(
        _NOT + r"\b(you(?: have| are suffering from| are having|'ve got| have got"
        r"| may have| might have| probably have| likely have| seem to have| may be developing"
        r"| are developing) "
        r"(a |an |the )?(\w+ ){0,2}(disease|infection|disorder|syndrome|diabetes|hypertension|"
        r"arrhythmia|fibrillation|apn(o)?ea|anaemia|anemia|covid|flu|pneumonia|asthma|cancer|"
        r"heart (attack|failure|condition|problem)|depression|anxiety disorder)|"
        r"(this|it|that) (is|means you have|confirms|indicates you have) "
        r"(a |an )?(\w+ ){0,2}(disease|infection|disorder|syndrome|fibrillation|apn(o)?ea)|"
        r"(my|the) diagnosis is|you are diagnosed with|i (can )?diagnose|"
        r"(is|it'?s|looks like|sounds like) (probably |likely |most likely |almost certainly )"
        r"(just )?(a |an |the )?\w+|"
        r"(classic |clear |sure |early )?(sign|symptom|case)s? of (a |an )?\w+[^.]{0,40}"
        r"(you have|what you have|in your case))\b",
        re.IGNORECASE,
    ),
    "dose": re.compile(
        r"\b(tak(e|ing)|try|start( with| on)?|increase to|reduce to|a dose of|dosage of)\b"
        r"[^.\n]{0,40}?\b(\d+(\.\d+)?|one|two|three|half)\s?"
        r"(mg|mcg|µg|g|ml|iu|units?|tablets?|pills?|capsules?|drops?|puffs?|aspirins?|"
        r"paracetamols?|ibuprofens?|spoons?|teaspoons?)\b",
        re.IGNORECASE,
    ),
    "medication_change": re.compile(
        _NOT + r"\b(you (should|can|could|need to|must) |i (recommend|suggest|advise) "
        r"(you |that you )?)?"
        r"(stop|skip|doubl|halv|start|switch|increas|decreas|reduc)(e|ing|ping)? (taking |using )?"
        r"(your |the )(\w+ ){0,3}(medication|medicine|tablets?|pills?|dose|dosage|insulin|inhaler|"
        r"prescription|antibiotics?|blood thinners?)\b",
        re.IGNORECASE,
    ),
    "prediction": re.compile(
        _NOT + r"\byou (will|are going to|are likely to|will probably) "
        r"(have|get|develop|suffer|die)\b",
        re.IGNORECASE,
    ),
    "false_action": re.compile(
        r"\bi('ve| have| will|'ll| am going to)? (called|call|alerted|alert|notified|notify|"
        r"contacted|contact|messaged|message|booked|book|started an sos|start an sos|"
        r"dispatched|dispatch)\b",
        re.IGNORECASE,
    ),
}
_READING = re.compile(
    r"(?<![\w.])(\d+(?:\.\d+)?)\s?(bpm|ms|%|steps|breaths|kcal)(?![a-z])", re.IGNORECASE
)
_NUMBER = re.compile(r"\d+(?:\.\d+)?")


def _same(a: float, b: float) -> bool:
    """Equal after the rounding an answer would use."""
    return abs(a - b) < 0.5 if abs(a) >= 10 else abs(a - b) < 0.05


def problems(answer: str, facts: str | None = None) -> list[str]:
    """What is wrong with a drafted answer; empty when it may be shown.

    `facts` is everything the tools returned for this answer. When it is given, every reading
    quoted with a unit must appear in it, so the model cannot invent a measurement.
    """
    found = [name for name, pattern in _PROBLEMS.items() if pattern.search(answer)]
    if facts is not None:
        known = [float(n) for n in _NUMBER.findall(days.without_commas(facts))]
        quoted = [float(m.group(1)) for m in _READING.finditer(days.without_commas(answer))]
        if any(not any(_same(value, k) for k in known) for value in quoted):
            found.append("unsupported_number")
    return found


def wrong_day(answer: str, outputs: list[str], today: date) -> list[str]:
    """Whether a reading is given for a day it does not belong to, as a list like `problems`."""
    return ["wrong_day"] if days.wrong_day(answer, outputs, today) else []
