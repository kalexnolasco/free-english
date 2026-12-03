"""One practice turn as a LangGraph graph.

    guard ──(refused)──────────────────────────────▶ END
      │
      ▼
    specialist (the chosen agent replies) ──(agent corrects?)──▶ coach (mistakes, in Spanish) ──▶ END
                                          └───────(no)─────────────────────────────────────────▶ END

The graph holds no database: governance (plans, limits, budget, ledger) runs before and after it, in
governance.py, so the same graph can be tested alone. Token counts come back in the state for the ledger.
"""

from __future__ import annotations

from functools import lru_cache
from typing import TypedDict

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph

from free_english_api.agents.models import chat_model
from free_english_api.agents.specs import AGENTS, COACH_INSTRUCTIONS, GROUND_RULES, LEVEL_STYLE, SCENARIOS
from free_english_api.settings import Settings


class TurnState(TypedDict, total=False):
    agent: str
    level: str
    scenario: str | None
    lesson_brief: str | None  # the lesson's title, words and grammar, when the agent works on one
    history: list[tuple[str, str]]  # (role, text), oldest first, already cut to the plan's window
    text: str  # what the learner just wrote
    max_chars: int
    refused: str | None  # why the guard stopped the turn
    reply: str
    feedback: str | None
    model: str
    input_tokens: int
    output_tokens: int


def system_prompt(state: TurnState) -> str:
    spec = AGENTS[state["agent"]]
    parts = [GROUND_RULES, f"Learner's level: {state['level']}. {LEVEL_STYLE[state['level']]}", f"Your job: {spec.instructions}"]
    if spec.needs_scenario and state.get("scenario"):
        parts.append(f"Scenario: {SCENARIOS[state['scenario']].setting}")
    if spec.needs_lesson and state.get("lesson_brief"):
        parts.append(f"The lesson:\n{state['lesson_brief']}")
    return "\n\n".join(parts)


def guard(state: TurnState) -> TurnState:
    """Cheap checks before any model is called: an empty or too long message never costs a token."""
    text = " ".join(state.get("text", "").split())
    if not text:
        return {"refused": "empty"}
    if len(text) > state.get("max_chars", 800):
        return {"refused": "too_long"}
    return {"text": text, "refused": None}


@lru_cache(maxsize=4)
def build_graph(settings: Settings):
    """Compiled once per settings (the model choice depends on them)."""

    def specialist(state: TurnState) -> TurnState:
        spec = AGENTS[state["agent"]]
        model, name = chat_model(settings, "agent", max_tokens=spec.max_output_tokens, temperature=spec.temperature)
        messages: list[BaseMessage] = [SystemMessage(system_prompt(state))]
        for role, text in state.get("history", []):
            messages.append(HumanMessage(text) if role == "learner" else AIMessage(text))
        messages.append(HumanMessage(state["text"]))
        answer = model.invoke(messages)
        usage = answer.usage_metadata or {}
        return {
            "reply": str(answer.content).strip(),
            "model": name,
            "input_tokens": state.get("input_tokens", 0) + usage.get("input_tokens", 0),
            "output_tokens": state.get("output_tokens", 0) + usage.get("output_tokens", 0),
        }

    def coach(state: TurnState) -> TurnState:
        model, _ = chat_model(settings, "coach", max_tokens=90, temperature=0)
        answer = model.invoke([SystemMessage(f"{COACH_INSTRUCTIONS}\n\nLevel: {state['level']}"), HumanMessage(state["text"])])
        usage = answer.usage_metadata or {}
        verdict = str(answer.content).strip()
        return {
            "feedback": None if verdict.upper().rstrip(".") == "OK" else verdict,
            "input_tokens": state.get("input_tokens", 0) + usage.get("input_tokens", 0),
            "output_tokens": state.get("output_tokens", 0) + usage.get("output_tokens", 0),
        }

    graph = StateGraph(TurnState)
    graph.add_node("guard", guard)
    graph.add_node("specialist", specialist)
    graph.add_node("coach", coach)
    graph.add_edge(START, "guard")
    graph.add_conditional_edges("guard", lambda s: END if s.get("refused") else "specialist", ["specialist", END])
    graph.add_conditional_edges("specialist", lambda s: "coach" if AGENTS[s["agent"]].corrects else END, ["coach", END])
    graph.add_edge("coach", END)
    return graph.compile()


def run_turn(settings: Settings, state: TurnState) -> TurnState:
    return build_graph(settings).invoke({"input_tokens": 0, "output_tokens": 0, "feedback": None, **state})
