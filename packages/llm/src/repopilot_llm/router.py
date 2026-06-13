"""LLMRouter: per-node model routing with cost accounting.

Each agent node declares a route name; the router maps it to a provider +
model from YAML config (packages/agent/config/models.yaml). Cheap fast
models handle classification; an `escalation` route exists for one retry
of a low-confidence node with a stronger model. Every call returns exact
token counts and dollar cost so runs can enforce a per-run cost ceiling.
"""

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeVar

import httpx
import yaml
from pydantic import BaseModel
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential_jitter

from repopilot_core.settings import get_settings

SchemaT = TypeVar("SchemaT", bound=BaseModel)


@dataclass
class RouteConfig:
    provider: str
    model: str
    temperature: float
    input_cost_per_mtok: float
    output_cost_per_mtok: float


@dataclass
class LLMResponse:
    text: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    model: str


def _field_max_length(spec: dict[str, Any]) -> int | None:
    """maxLength for a JSON-schema property, including Optional (anyOf) fields."""
    if "maxLength" in spec:
        return int(spec["maxLength"])
    for sub in spec.get("anyOf", []):
        if isinstance(sub, dict) and "maxLength" in sub:
            return int(sub["maxLength"])
    return None


def _clamp_string_lengths(data: Any, json_schema: dict[str, Any]) -> None:
    """Truncate string fields that exceed their schema maxLength, in place.

    Walks the top-level properties of a flat structured schema; clips at a
    word boundary near the cap with an ellipsis so the summary stays readable.
    """
    if not isinstance(data, dict):
        return
    for name, spec in json_schema.get("properties", {}).items():
        value = data.get(name)
        if not isinstance(value, str) or not isinstance(spec, dict):
            continue
        cap = _field_max_length(spec)
        if cap is None or len(value) <= cap:
            continue
        head = value[: cap - 1].rstrip()
        if " " in head:
            head = head[: head.rfind(" ")].rstrip()
        data[name] = f"{head}…"


class ChatProvider(ABC):
    @abstractmethod
    async def complete(
        self,
        model: str,
        messages: list[dict[str, str]],
        temperature: float,
        json_schema: dict[str, Any] | None,
    ) -> tuple[str, int, int]:
        """Return (text, input_tokens, output_tokens)."""


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code >= 500 or exc.response.status_code == 429
    return isinstance(exc, httpx.TransportError)


_retry = retry(
    retry=retry_if_exception(_is_retryable),
    stop=stop_after_attempt(3),
    wait=wait_exponential_jitter(initial=1, max=20),
    reraise=True,
)


class GroqProvider(ChatProvider):
    """OpenAI-compatible chat completions API."""

    BASE_URL = "https://api.groq.com/openai/v1/chat/completions"

    def __init__(self) -> None:
        self._api_key = get_settings().groq_api_key.get_secret_value()
        self._http = httpx.AsyncClient(timeout=60)

    @_retry
    async def complete(
        self,
        model: str,
        messages: list[dict[str, str]],
        temperature: float,
        json_schema: dict[str, Any] | None,
    ) -> tuple[str, int, int]:
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
        }
        if json_schema is not None:
            payload["response_format"] = {"type": "json_object"}
        response = await self._http.post(
            self.BASE_URL,
            headers={"Authorization": f"Bearer {self._api_key}"},
            json=payload,
        )
        response.raise_for_status()
        data = response.json()
        usage = data.get("usage", {})
        return (
            data["choices"][0]["message"]["content"],
            usage.get("prompt_tokens", 0),
            usage.get("completion_tokens", 0),
        )


class GeminiProvider(ChatProvider):
    BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

    def __init__(self) -> None:
        self._api_key = get_settings().google_api_key.get_secret_value()
        self._http = httpx.AsyncClient(timeout=90)

    @_retry
    async def complete(
        self,
        model: str,
        messages: list[dict[str, str]],
        temperature: float,
        json_schema: dict[str, Any] | None,
    ) -> tuple[str, int, int]:
        system_parts = [m["content"] for m in messages if m["role"] == "system"]
        contents = [
            {
                "role": "model" if m["role"] == "assistant" else "user",
                "parts": [{"text": m["content"]}],
            }
            for m in messages
            if m["role"] != "system"
        ]
        generation_config: dict[str, Any] = {"temperature": temperature}
        if json_schema is not None:
            generation_config["responseMimeType"] = "application/json"
        payload: dict[str, Any] = {"contents": contents, "generationConfig": generation_config}
        if system_parts:
            payload["systemInstruction"] = {"parts": [{"text": "\n\n".join(system_parts)}]}
        response = await self._http.post(
            self.BASE_URL.format(model=model),
            params={"key": self._api_key},
            json=payload,
        )
        response.raise_for_status()
        data = response.json()
        usage = data.get("usageMetadata", {})
        return (
            data["candidates"][0]["content"]["parts"][0]["text"],
            usage.get("promptTokenCount", 0),
            usage.get("candidatesTokenCount", 0),
        )


class FakeChatProvider(ChatProvider):
    """Scripted responses keyed by route hint in the first system message,
    falling back to a default. Records every call for assertions."""

    def __init__(self, responses: dict[str, str] | None = None, default: str = "{}") -> None:
        self.responses = responses or {}
        self.default = default
        self.calls: list[dict[str, Any]] = []

    async def complete(
        self,
        model: str,
        messages: list[dict[str, str]],
        temperature: float,
        json_schema: dict[str, Any] | None,
    ) -> tuple[str, int, int]:
        self.calls.append({"model": model, "messages": messages})
        text = self.default
        for key, value in self.responses.items():
            if any(key in m["content"] for m in messages):
                text = value
                break
        return text, 100, 50


class LLMRouter:
    def __init__(
        self,
        routes: dict[str, RouteConfig],
        providers: dict[str, ChatProvider],
    ) -> None:
        self._routes = routes
        self._providers = providers

    @classmethod
    def from_yaml(cls, path: Path, providers: dict[str, ChatProvider]) -> "LLMRouter":
        raw = yaml.safe_load(path.read_text())
        routes = {
            name: RouteConfig(
                provider=cfg["provider"],
                model=cfg["model"],
                temperature=cfg.get("temperature", 0.0),
                input_cost_per_mtok=cfg.get("input_cost_per_mtok", 0.0),
                output_cost_per_mtok=cfg.get("output_cost_per_mtok", 0.0),
            )
            for name, cfg in raw["routes"].items()
        }
        return cls(routes, providers)

    def route(self, name: str) -> RouteConfig:
        if name not in self._routes:
            raise KeyError(f"no route named {name!r}")
        return self._routes[name]

    async def complete(
        self,
        route_name: str,
        messages: list[dict[str, str]],
        temperature: float | None = None,
    ) -> LLMResponse:
        config = self.route(route_name)
        provider = self._providers[config.provider]
        text, input_tokens, output_tokens = await provider.complete(
            config.model,
            messages,
            config.temperature if temperature is None else temperature,
            json_schema=None,
        )
        return LLMResponse(
            text=text,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=(
                input_tokens * config.input_cost_per_mtok
                + output_tokens * config.output_cost_per_mtok
            )
            / 1_000_000,
            model=config.model,
        )

    async def complete_structured(
        self,
        route_name: str,
        messages: list[dict[str, str]],
        schema: type[SchemaT],
        temperature: float | None = None,
    ) -> tuple[SchemaT, LLMResponse]:
        """JSON-mode completion validated against a Pydantic schema.

        The schema (with field descriptions) is appended to the system
        message so weak models reliably emit the right shape.
        """
        config = self.route(route_name)
        provider = self._providers[config.provider]
        json_schema = schema.model_json_schema()
        schema_hint = (
            "\n\nRespond with a single JSON object matching this JSON Schema exactly:\n"
            + json.dumps(json_schema)
        )
        augmented = [dict(m) for m in messages]
        if augmented and augmented[0]["role"] == "system":
            augmented[0]["content"] += schema_hint
        else:
            augmented.insert(0, {"role": "system", "content": schema_hint.strip()})

        text, input_tokens, output_tokens = await provider.complete(
            config.model,
            augmented,
            config.temperature if temperature is None else temperature,
            json_schema=json_schema,
        )
        # Models sometimes wrap JSON in fences despite JSON mode.
        cleaned = text.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[1].rsplit("```", 1)[0].strip()
        # Weak models often overrun max_length on free-text fields (e.g. a
        # rambling reasoning_summary). Truncate to the schema bound rather
        # than failing the whole run — the cap exists for storage/cost, and
        # a clipped summary is strictly better than a crashed triage.
        try:
            raw = json.loads(cleaned)
        except json.JSONDecodeError:
            parsed = schema.model_validate_json(cleaned)  # surface the real error
        else:
            _clamp_string_lengths(raw, json_schema)
            parsed = schema.model_validate(raw)
        response = LLMResponse(
            text=text,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=(
                input_tokens * config.input_cost_per_mtok
                + output_tokens * config.output_cost_per_mtok
            )
            / 1_000_000,
            model=config.model,
        )
        return parsed, response
