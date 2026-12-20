"""The language model behind the assistant. Everything else talks to `Model`, so tests can
replace it and no other module knows which provider is in use."""

import json
from dataclasses import dataclass, field
from typing import Any, Protocol

import anthropic
from google import genai
from google.genai import types as google_types

from app.core.config import get_settings
from app.core.errors import AppError

MAX_TOKENS = 4000
UNAVAILABLE = AppError(503, "assistant_unavailable", "The assistant can't answer right now.")
BUSY = AppError(503, "assistant_busy", "The AI service is busy. Try again in a minute.")
LIMIT_REACHED = AppError(
    503,
    "assistant_limit_reached",
    "The AI service's free daily limit has been reached. Try again tomorrow.",
)


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class Turn:
    text: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    refused: bool = False
    content: Any = None  # the provider's own blocks, sent back unchanged on the next request


class Model(Protocol):
    provider: str  # who receives the patient's words: "anthropic" or "google"

    def reply(
        self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> Turn:
        """One model turn. Raises AppError(503) when the provider can't be reached."""
        ...


class ClaudeModel:
    provider = "anthropic"

    def __init__(self, api_key: str, model: str) -> None:
        self._client = anthropic.Anthropic(api_key=api_key, timeout=60.0)
        self._model = model

    def reply(
        self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> Turn:
        request: dict[str, Any] = {
            "model": self._model,
            "max_tokens": MAX_TOKENS,
            "system": system,
            "messages": messages,
            "tools": tools,
            "output_config": {"effort": "medium"},
            # If the model declines on policy grounds, the API retries on its default fallback.
            "betas": ["server-side-fallback-2026-07-01"],
            "fallbacks": "default",
        }
        try:
            response: Any = self._client.beta.messages.create(**request)
        except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as exc:
            raise AppError(
                503, "assistant_not_configured", "The assistant's key was not accepted."
            ) from exc
        except (anthropic.APIStatusError, anthropic.APIConnectionError) as exc:
            raise UNAVAILABLE from exc
        text = "".join(block.text for block in response.content if block.type == "text")
        calls = [
            ToolCall(block.id, block.name, dict(block.input))
            for block in response.content
            if block.type == "tool_use"
        ]
        if response.stop_reason == "max_tokens":
            raise UNAVAILABLE
        refused = response.stop_reason == "refusal"
        return Turn(text.strip(), [] if refused else calls, refused, response.content)


def _plain(schema: Any) -> Any:
    """A tool schema without the keys only Anthropic understands."""
    if isinstance(schema, dict):
        return {k: _plain(v) for k, v in schema.items() if k != "additionalProperties"}
    return [_plain(item) for item in schema] if isinstance(schema, list) else schema


def _as_text(output: Any) -> str:
    return output if isinstance(output, str) else json.dumps(output)


def _text_step(kind: str, text: str) -> dict[str, Any]:
    return {"type": kind, "content": [{"type": "text", "text": text}]}


class GeminiModel:
    """Google's Gemini through the Interactions API, stateless (`store=False`).

    The rest of the app builds messages in Anthropic's shape; this class translates them into
    Gemini "steps" and back. The model's own steps are returned in `Turn.content` and sent back
    unchanged, as the API requires.
    """

    provider = "google"

    def __init__(self, api_key: str, model: str) -> None:
        # One attempt, and never a retry on 429: on the free tier the SDK would otherwise wait
        # for the daily limit to reset, which can be hours.
        once = google_types.HttpRetryOptions(attempts=1, http_status_codes=[503])
        self._client = genai.Client(
            api_key=api_key, http_options=google_types.HttpOptions(retry_options=once)
        )
        self._model = model

    @staticmethod
    def steps(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        steps: list[dict[str, Any]] = []
        names: dict[str, str] = {}
        for message in messages:
            content = message["content"]
            if isinstance(content, str):
                kind = "user_input" if message["role"] == "user" else "model_output"
                steps.append(_text_step(kind, content))
            elif message["role"] == "assistant":
                for step in content:
                    if step.get("type") == "function_call":
                        names[step["id"]] = step["name"]
                    steps.append(step)
            else:
                for block in content:
                    output = block["content"]
                    steps.append(
                        {
                            "type": "function_result",
                            "call_id": block["tool_use_id"],
                            "name": names.get(block["tool_use_id"], ""),
                            "is_error": bool(block.get("is_error")),
                            "result": [{"type": "text", "text": _as_text(output)}],
                        }
                    )
        return steps

    def reply(
        self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> Turn:
        request: dict[str, Any] = {
            "model": self._model,
            "input": self.steps(messages),
            "system_instruction": system,
            "store": False,  # nothing is kept on the provider's side for later turns
            # Free-tier replies are slow; the safety checks do not depend on long reasoning.
            "generation_config": {"thinking_level": "low"},
        }
        if tools:
            request["tools"] = [
                {
                    "type": "function",
                    "name": tool["name"],
                    "description": tool["description"],
                    "parameters": _plain(tool["input_schema"]),
                }
                for tool in tools
            ]
        try:
            response: Any = self._client.interactions.create(**request, timeout=60.0)
        except Exception as exc:  # the SDK raises several unrelated error families
            status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
            if status == 429:
                # The daily allowance is gone, or just this minute's.
                raise (LIMIT_REACHED if "per day" in str(exc).lower() else BUSY) from exc
            if status in (400, 401, 403) and "key" in str(exc).lower():
                raise AppError(
                    503, "assistant_not_configured", "The assistant's key was not accepted."
                ) from exc
            raise UNAVAILABLE from exc
        if response.status not in ("completed", "requires_action"):
            raise UNAVAILABLE
        steps = [step.model_dump(exclude_none=True) for step in response.steps or []]
        calls = [
            ToolCall(step["id"], step["name"], dict(step.get("arguments") or {}))
            for step in steps
            if step["type"] == "function_call"
        ]
        text = (response.output_text or "").strip()
        if not text and not calls:
            # Blocked or empty: there is nothing safe to show.
            return Turn("", [], refused=True, content=steps)
        return Turn(text, calls, False, steps)


def get_model() -> Model | None:
    """The configured model, or None when no key has been set. Anthropic wins if both are."""
    settings = get_settings()
    if settings.anthropic_api_key is not None:
        return ClaudeModel(settings.anthropic_api_key.get_secret_value(), settings.assistant_model)
    if settings.gemini_api_key is not None:
        return GeminiModel(settings.gemini_api_key.get_secret_value(), settings.gemini_model)
    return None
