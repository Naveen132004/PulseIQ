"""Reusable validated field types."""

from datetime import UTC, date, datetime, timedelta
from typing import Annotated

from pydantic import AfterValidator, AwareDatetime, StringConstraints


def age_on_today(born: date) -> int:
    today = date.today()
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def _not_future_date(value: date) -> date:
    # One day of slack: the server runs in UTC and users may be ahead of it.
    if value > date.today() + timedelta(days=1):
        raise ValueError("The date can't be in the future")
    if value.year < 1900:
        raise ValueError("Check the year")
    return value


def _not_future_time(value: datetime) -> datetime:
    if value > datetime.now(UTC) + timedelta(minutes=5):
        raise ValueError("The time can't be in the future")
    return value


def _text(maximum: int) -> StringConstraints:
    return StringConstraints(strip_whitespace=True, min_length=1, max_length=maximum)


def _optional(maximum: int) -> StringConstraints:
    return StringConstraints(strip_whitespace=True, max_length=maximum)


Name = Annotated[str, _text(120)]
Title = Annotated[str, _text(150)]
# Optional text: trimmed, length-checked, and stored as NULL when blank.
_BlankToNone = AfterValidator(lambda value: value or None)
OptionalText80 = Annotated[Annotated[str, _optional(80)] | None, _BlankToNone]
OptionalText120 = Annotated[Annotated[str, _optional(120)] | None, _BlankToNone]
OptionalText200 = Annotated[Annotated[str, _optional(200)] | None, _BlankToNone]
OptionalText1000 = Annotated[Annotated[str, _optional(1000)] | None, _BlankToNone]
OptionalText2000 = Annotated[Annotated[str, _optional(2000)] | None, _BlankToNone]
PastDate = Annotated[date, AfterValidator(_not_future_date)]
PastDateTime = Annotated[AwareDatetime, AfterValidator(_not_future_time)]

Address = Annotated[str, _text(300)]
ShortName = Annotated[str, _text(80)]
LongText = Annotated[str, _text(4000)]
Phone = Annotated[str, StringConstraints(pattern=r"^\+?[0-9][0-9 -]{6,17}$")]
# Only web addresses: anything else, such as javascript:, would run when clicked.
Website = Annotated[str, StringConstraints(max_length=200, pattern=r"^https?://[^\s<>\"]{3,190}$")]
RegistrationNo = Annotated[
    str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9/ -]{3,40}$")
]
