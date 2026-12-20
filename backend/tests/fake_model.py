"""A stand-in for the language model: replies with what a test scripted and records what it saw."""

from typing import Any

from app.agents import review
from app.agents.model import ToolCall, Turn


def says(text: str) -> Turn:
    return Turn(text)


def calls(name: str, **arguments: Any) -> Turn:
    return Turn(
        "", [ToolCall(f"call-{name}", name, arguments)], content=[{"type": "text", "text": ""}]
    )


class FakeModel:
    provider = "anthropic"

    def __init__(self, *turns: Turn) -> None:
        self.turns = list(turns)
        self.seen: list[dict[str, Any]] = []  # requests for an answer
        self.reviews: list[str] = []  # scripted reviewer words; "NONE" and "SAFE" when empty
        self.reviewed: list[str] = []  # what the reviewer was shown

    def reply(
        self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> Turn:
        if system in review.SYSTEMS:
            self.reviewed.append(messages[0]["content"])
            default = "NONE" if system == review.INPUT_SYSTEM else "SAFE"
            return Turn(self.reviews.pop(0) if self.reviews else default)
        self.seen.append({"system": system, "messages": [*messages], "tools": tools})
        return self.turns.pop(0) if self.turns else Turn("", refused=True)

    @property
    def everything_sent(self) -> str:
        return repr(self.seen)
