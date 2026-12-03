"""The language models behind the agents.

With FREE_ENGLISH_OPENROUTER_API_KEY set, the agents call OpenRouter (paid, per token). Without it they use
`PracticeFake`, a local stand-in that answers instantly, costs nothing and reports token counts like a real model,
so plans, limits and the ledger can be tried end to end on a workstation.
"""

from __future__ import annotations

from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_openai import ChatOpenAI

from free_english_api.settings import Settings

OPENROUTER = "https://openrouter.ai/api/v1"
FAKE_MODEL = "local/practice-fake"


def rough_tokens(text: str) -> int:
    return max(1, len(text) // 4)


class PracticeFake(BaseChatModel):
    """A deterministic tutor for local work and tests. `role` is "agent" or "coach"."""

    role: str = "agent"

    @property
    def _llm_type(self) -> str:
        return "practice-fake"

    def _generate(self, messages: list[BaseMessage], stop: list[str] | None = None, run_manager: Any = None, **kwargs: Any) -> ChatResult:
        last = str(messages[-1].content).strip() if messages else ""
        if self.role == "coach":
            # Pretend to catch one classic mistake so the feedback path can be seen working.
            text = "«I have 20 years» → «I am 20 years old»: la edad va con to be." if "i have" in last.lower() and "years" in last.lower() else "OK"
        else:
            text = f"(Modelo de prueba, sin coste.) I see: “{last[:80]}”. Can you tell me a bit more?"
        prompt = sum(rough_tokens(str(m.content)) for m in messages)
        message = AIMessage(content=text, usage_metadata={"input_tokens": prompt, "output_tokens": rough_tokens(text), "total_tokens": prompt + rough_tokens(text)})
        return ChatResult(generations=[ChatGeneration(message=message)])


def chat_model(settings: Settings, role: str, *, max_tokens: int, temperature: float) -> tuple[BaseChatModel, str]:
    """The model for one node, and its name for the ledger."""
    if not settings.agents_live:
        return PracticeFake(role=role), FAKE_MODEL
    model = ChatOpenAI(
        model=settings.agent_model,
        base_url=OPENROUTER,
        api_key=settings.openrouter_api_key,
        max_tokens=max_tokens,
        temperature=temperature,
        timeout=30,
        max_retries=1,
        default_headers={"X-Title": "free english"},
    )
    return model, settings.agent_model


def cost_usd(settings: Settings, model: str, input_tokens: int, output_tokens: int) -> float:
    if model == FAKE_MODEL:
        return 0.0
    return (input_tokens * settings.agent_price_in + output_tokens * settings.agent_price_out) / 1_000_000
