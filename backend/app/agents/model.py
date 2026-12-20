"""The language model behind the assistant. Everything else talks to `Model`, so tests can
replace it and no other module knows which provider is in use."""

from dataclasses import dataclass, field
from typing import Any, Protocol

import anthropic

from app.core.config import get_settings
from app.core.errors import AppError

MAX_TOKENS = 4000
UNAVAILABLE = AppError(503, "assistant_unavailable", "The assistant can't answer right now.")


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
    def reply(
        self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> Turn:
        """One model turn. Raises AppError(503) when the provider can't be reached."""
        ...


class ClaudeModel:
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


def get_model() -> Model | None:
    """The configured model, or None when no key has been set."""
    settings = get_settings()
    if settings.anthropic_api_key is None:
        return None
    return ClaudeModel(settings.anthropic_api_key.get_secret_value(), settings.assistant_model)
