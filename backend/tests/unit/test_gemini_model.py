"""The Gemini adapter: translating the app's messages into Gemini steps and back.

No request leaves the machine: the SDK client is replaced by a stand-in.
"""

from datetime import date
from types import SimpleNamespace
from typing import Any

import pytest
from google.genai import errors as google_errors

from app.agents import loop, tools
from app.agents.model import GeminiModel
from app.core.errors import AppError


class Step(SimpleNamespace):
    def model_dump(self, exclude_none: bool = False) -> dict[str, Any]:
        return dict(self.__dict__)


class Client:
    def __init__(self, *responses: Any) -> None:
        self.responses = list(responses)
        self.requests: list[dict[str, Any]] = []
        self.interactions = SimpleNamespace(create=self.create)

    def create(self, **request: Any) -> Any:
        self.requests.append(request)
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def response(*steps: Step, text: str | None = None, status: str = "completed") -> Any:
    return SimpleNamespace(status=status, steps=list(steps), output_text=text)


def model(*responses: Any) -> tuple[GeminiModel, Client]:
    made = GeminiModel("not-a-real-key", "gemini-test")
    client = Client(*responses)
    made._client = client  # type: ignore[assignment]
    return made, client


def test_a_whole_answer_with_a_tool_call_round_trips():
    thought = Step(type="thought", signature="c2ln")
    call = Step(type="function_call", id="call-1", name="get_alerts", arguments={})
    answer = Step(type="model_output", content=[{"type": "text", "text": "No alerts."}])
    gemini, client = model(
        response(text="NONE"),  # the urgent review
        response(thought, call, status="requires_action"),
        response(answer, text="No alerts."),
        response(text="SAFE"),  # the output review
    )
    history = [
        {"role": "user", "content": "hello"},
        {"role": "assistant", "content": "Hi."},
    ]
    result = loop.answer(
        gemini,
        "Any alerts?",
        history,
        tools.DEFINITIONS,
        lambda name, arguments: [],
        date(2027, 1, 1),
    )
    assert (result.kind, result.text, result.tools_used) == ("answer", "No alerts.", ["get_alerts"])

    # The urgent review, the draft, the tool result, and the output review.
    first, second = client.requests[1], client.requests[2]
    assert first["store"] is False and first["system_instruction"].startswith(loop.SYSTEM)
    assert [step["type"] for step in first["input"]] == ["user_input", "model_output", "user_input"]
    assert first["system_instruction"].endswith("Today is Friday 1 January 2027.")
    declared = first["tools"][0]
    assert declared["type"] == "function" and "additionalProperties" not in str(declared)
    # The model's own steps go back unchanged, thought signature included, then the result.
    assert second["input"][3:5] == [thought.model_dump(), call.model_dump()]
    assert second["input"][5] == {
        "type": "function_result",
        "call_id": "call-1",
        "name": "get_alerts",
        "is_error": False,
        "result": [{"type": "text", "text": "[]"}],
    }
    assert "tools" not in client.requests[0]  # the reviewer gets no tools


def test_a_blocked_or_empty_reply_is_never_shown_as_an_answer():
    gemini, _ = model(response(text=None))
    turn = gemini.reply("system", [{"role": "user", "content": "hi"}], [])
    assert (turn.refused, turn.text, turn.tool_calls) == (True, "", [])


@pytest.mark.parametrize(
    ("failure", "code"),
    [
        (
            google_errors.APIError(400, {"error": {"message": "API key not valid"}}),
            "assistant_not_configured",
        ),
        (
            google_errors.APIError(429, {"error": {"message": "limit: 20 requests per day"}}),
            "assistant_limit_reached",
        ),
        (
            google_errors.APIError(429, {"error": {"message": "limit: 10 requests per minute"}}),
            "assistant_busy",
        ),
        (google_errors.APIError(500, {"error": {"message": "oops"}}), "assistant_unavailable"),
        (ConnectionError("offline"), "assistant_unavailable"),
        (response(status="failed"), "assistant_unavailable"),
    ],
)
def test_provider_failures_become_a_plain_unavailable_error(failure: Any, code: str):
    gemini, _ = model(failure)
    with pytest.raises(AppError) as caught:
        gemini.reply("system", [{"role": "user", "content": "hi"}], [])
    assert (caught.value.status, caught.value.code) == (503, code)
