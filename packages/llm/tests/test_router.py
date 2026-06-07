import pytest
from pydantic import BaseModel

from repopilot_llm.router import FakeChatProvider, LLMRouter, RouteConfig


class _Out(BaseModel):
    answer: str
    score: float


def _router(provider: FakeChatProvider) -> LLMRouter:
    return LLMRouter(
        routes={
            "classify": RouteConfig(
                provider="fake",
                model="fake-model",
                temperature=0.0,
                input_cost_per_mtok=1.0,
                output_cost_per_mtok=2.0,
            )
        },
        providers={"fake": provider},
    )


async def test_complete_returns_cost_from_token_counts() -> None:
    router = _router(FakeChatProvider(default="hello"))
    response = await router.complete("classify", [{"role": "user", "content": "hi"}])
    assert response.text == "hello"
    # 100 input tokens * $1/M + 50 output * $2/M
    assert response.cost_usd == pytest.approx((100 * 1.0 + 50 * 2.0) / 1_000_000)


async def test_complete_structured_parses_and_appends_schema() -> None:
    provider = FakeChatProvider(default='{"answer": "ok", "score": 0.9}')
    router = _router(provider)
    parsed, _ = await router.complete_structured(
        "classify", [{"role": "system", "content": "sys"}], schema=_Out
    )
    assert parsed.answer == "ok"
    assert "JSON Schema" in provider.calls[0]["messages"][0]["content"]


async def test_complete_structured_strips_code_fences() -> None:
    provider = FakeChatProvider(default='```json\n{"answer": "ok", "score": 1.0}\n```')
    parsed, _ = await _router(provider).complete_structured(
        "classify", [{"role": "user", "content": "x"}], schema=_Out
    )
    assert parsed.score == 1.0


async def test_unknown_route_raises() -> None:
    router = _router(FakeChatProvider())
    with pytest.raises(KeyError):
        await router.complete("nonexistent", [])
