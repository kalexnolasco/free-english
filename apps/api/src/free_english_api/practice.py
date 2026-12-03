"""Premium practice: conversations with the specialised agents, under the plan's limits.

Every turn goes through governance (governance.py) before the graph runs and is written to the ledger after it.
A refusal answers with the reason and a Spanish message the web shows as is:
402 for the plan, 429 for a limit or the monthly budget, 503 when agents are switched off.
"""

from __future__ import annotations

from dataclasses import asdict
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from free_english_api.accounts import Config, Db, Me, same_origin_only
from free_english_api.agents.graph import run_turn
from free_english_api.agents.models import cost_usd
from free_english_api.agents.specs import AGENTS, LEVELS, SCENARIOS
from free_english_api.content import Lesson
from free_english_api.course import get_lessons
from free_english_api.db import Conversation, Message, User, aware
from free_english_api.governance import REASONS, Usage, conversations_today, record, refusal, report, usage_of
from free_english_api.plans import PLANS, Plan, plan_of, subscription_of

router = APIRouter()
Level = Literal["A1", "A2", "B1", "B2"]
STATUS = {"plan": 402, "disabled": 503, "empty": 422, "too_long": 422, "error": 502}


def refuse(reason: str) -> HTTPException:
    return HTTPException(status_code=STATUS.get(reason, 429), detail={"reason": reason, "message": REASONS[reason]})


# --- what there is ----------------------------------------------------------------------------------------------


class AgentInfo(BaseModel):
    id: str
    name: str
    description: str
    needs_lesson: bool
    needs_scenario: bool
    corrects: bool


class ScenarioInfo(BaseModel):
    id: str
    name: str
    min_level: str


class Catalogue(BaseModel):
    agents: list[AgentInfo]
    scenarios: list[ScenarioInfo]


@router.get("/agents")
def agents(settings: Config) -> Catalogue:
    return Catalogue(
        agents=[AgentInfo(id=a.id, name=a.name, description=a.description, needs_lesson=a.needs_lesson, needs_scenario=a.needs_scenario, corrects=a.corrects) for a in AGENTS.values() if a.id not in settings.agents_disabled],
        scenarios=[ScenarioInfo(id=s.id, name=s.name, min_level=s.min_level) for s in SCENARIOS.values()],
    )


class PlanView(BaseModel):
    plan: str
    name: str
    status: str | None
    renews_or_ends: str | None
    agents: bool
    usage: dict[str, int]
    limits: dict[str, int]
    can_subscribe: bool
    can_manage: bool
    model_is_fake: bool


def plan_view(db: Session, settings: Config, user: User) -> PlanView:
    plan = plan_of(db, user)
    sub = subscription_of(db, user)
    usage: Usage = usage_of(db, user, plan)
    limits = {k: getattr(plan, k) for k in ("messages_per_day", "tokens_per_month", "conversations_per_day", "turns_per_conversation", "input_chars")}
    return PlanView(
        plan=plan.id,
        name=plan.name,
        status=sub.status if sub else None,
        renews_or_ends=aware(sub.current_period_end).isoformat() if sub and sub.current_period_end else None,
        agents=plan.agents,
        usage={"messages_today": usage.messages_today, "tokens_this_month": usage.tokens_this_month},
        limits=limits,
        can_subscribe=settings.billing and not plan.agents,
        can_manage=settings.billing and bool(sub and sub.stripe_customer_id),
        model_is_fake=not settings.agents_live,
    )


@router.get("/me/plan")
def my_plan(user: Me, db: Db, settings: Config) -> PlanView:
    return plan_view(db, settings, user)


# --- conversations ----------------------------------------------------------------------------------------------


class NewConversation(BaseModel):
    agent: str
    level: Level
    lesson: str | None = Field(default=None, max_length=80)
    scenario: str | None = Field(default=None, max_length=32)


class TurnView(BaseModel):
    role: str
    text: str
    at: str


class ConversationView(BaseModel):
    id: str
    agent: str
    level: str
    lesson: str | None
    scenario: str | None
    created_at: str
    turns: list[TurnView] = []


def view(db: Session, conversation: Conversation, with_turns: bool = False) -> ConversationView:
    turns = []
    if with_turns:
        rows = db.scalars(select(Message).where(Message.conversation_id == conversation.id).order_by(Message.id))
        turns = [TurnView(role=m.role, text=m.text, at=aware(m.created_at).isoformat()) for m in rows]
    return ConversationView(
        id=conversation.id,
        agent=conversation.agent,
        level=conversation.level,
        lesson=conversation.lesson,
        scenario=conversation.scenario,
        created_at=aware(conversation.created_at).isoformat(),
        turns=turns,
    )


def lesson_brief(lessons: list[Lesson], lesson_id: str | None) -> str | None:
    lesson = next((lesson for lesson in lessons if lesson.id == lesson_id), None)
    if lesson is None:
        return None
    words = "; ".join(f"{item.term} ({item.translations.get('es', '')})" for item in lesson.vocabulary)
    goals = " ".join(lesson.objectives)
    return f"{lesson.title} ({lesson.level}). Goals: {goals}\nWords: {words}"


def owned(db: Session, user: User, conversation_id: str) -> Conversation:
    conversation = db.get(Conversation, conversation_id)
    if conversation is None or conversation.user_id != user.id:
        raise HTTPException(status_code=404, detail="conversation not found")
    return conversation


def gate(db: Session, settings: Config, user: User, agent: str) -> Plan:
    plan = plan_of(db, user)
    reason = refusal(db, settings, user, plan, agent)
    if reason:
        record(db, user, agent, reason)
        raise refuse(reason)
    return plan


@router.post("/practice/conversations", status_code=201, dependencies=[Depends(same_origin_only)])
def start(body: NewConversation, user: Me, db: Db, settings: Config, lessons: Annotated[list[Lesson], Depends(get_lessons)]) -> ConversationView:
    spec = AGENTS.get(body.agent)
    if spec is None:
        raise HTTPException(status_code=404, detail="agent not found")
    if spec.needs_scenario:
        scenario = SCENARIOS.get(body.scenario or "")
        if scenario is None:
            raise HTTPException(status_code=422, detail="choose a scenario")
        if LEVELS.index(scenario.min_level) > LEVELS.index(body.level):
            raise HTTPException(status_code=422, detail="this scenario is for a higher level")
    if spec.needs_lesson and lesson_brief(lessons, body.lesson) is None:
        raise HTTPException(status_code=422, detail="choose a lesson")
    plan = gate(db, settings, user, spec.id)
    if conversations_today(db, user) >= plan.conversations_per_day:
        record(db, user, spec.id, "conversations")
        raise refuse("conversations")
    conversation = Conversation(
        user_id=user.id,
        agent=spec.id,
        level=body.level,
        lesson=body.lesson if spec.needs_lesson else None,
        scenario=body.scenario if spec.needs_scenario else None,
    )
    db.add(conversation)
    db.commit()
    return view(db, conversation)


@router.get("/practice/conversations")
def mine(user: Me, db: Db) -> list[ConversationView]:
    rows = db.scalars(select(Conversation).where(Conversation.user_id == user.id).order_by(Conversation.created_at.desc()).limit(30))
    return [view(db, c) for c in rows]


@router.get("/practice/conversations/{conversation_id}")
def one(conversation_id: str, user: Me, db: Db) -> ConversationView:
    return view(db, owned(db, user, conversation_id), with_turns=True)


@router.delete("/practice/conversations/{conversation_id}", status_code=204, dependencies=[Depends(same_origin_only)])
def forget(conversation_id: str, user: Me, db: Db) -> None:
    conversation = owned(db, user, conversation_id)
    db.execute(delete(Message).where(Message.conversation_id == conversation.id))
    db.delete(conversation)
    db.commit()


class TurnIn(BaseModel):
    text: str = Field(max_length=4000)


class TurnOut(BaseModel):
    reply: str
    feedback: str | None
    usage: dict[str, int]
    limits: dict[str, int]


@router.post("/practice/conversations/{conversation_id}/turns", dependencies=[Depends(same_origin_only)])
def turn(conversation_id: str, body: TurnIn, user: Me, db: Db, settings: Config, lessons: Annotated[list[Lesson], Depends(get_lessons)]) -> TurnOut:
    conversation = owned(db, user, conversation_id)
    plan = gate(db, settings, user, conversation.agent)
    said = db.scalar(select(func.count()).where(Message.conversation_id == conversation.id, Message.role == "learner")) or 0
    if said >= plan.turns_per_conversation:
        record(db, user, conversation.agent, "turns")
        raise refuse("turns")
    past = db.scalars(select(Message).where(Message.conversation_id == conversation.id, Message.role != "feedback").order_by(Message.id.desc()).limit(plan.history_turns)).all()
    state = {
        "agent": conversation.agent,
        "level": conversation.level,
        "scenario": conversation.scenario,
        "lesson_brief": lesson_brief(lessons, conversation.lesson),
        "history": [(m.role, m.text) for m in reversed(past)],
        "text": body.text,
        "max_chars": plan.input_chars,
    }
    try:
        result = run_turn(settings, state)
    except Exception:
        record(db, user, conversation.agent, "error")
        raise refuse("error") from None
    if result.get("refused"):
        record(db, user, conversation.agent, "guard")
        raise refuse(result["refused"])
    tokens_in, tokens_out = result.get("input_tokens", 0), result.get("output_tokens", 0)
    db.add(Message(conversation_id=conversation.id, role="learner", text=result["text"]))
    db.add(Message(conversation_id=conversation.id, role="agent", text=result["reply"]))
    if result.get("feedback"):
        db.add(Message(conversation_id=conversation.id, role="feedback", text=result["feedback"]))
    record(db, user, conversation.agent, "ok", result["model"], tokens_in, tokens_out, cost_usd(settings, result["model"], tokens_in, tokens_out))
    usage = usage_of(db, user, plan)
    return TurnOut(
        reply=result["reply"],
        feedback=result.get("feedback"),
        usage={"messages_today": usage.messages_today, "tokens_this_month": usage.tokens_this_month},
        limits={"messages_per_day": plan.messages_per_day, "tokens_per_month": plan.tokens_per_month},
    )


# --- governance report --------------------------------------------------------------------------------------------


@router.get("/admin/governance")
def governance_report(user: Me, db: Db, settings: Config) -> dict:
    if user.email not in settings.admin_emails:
        raise HTTPException(status_code=404, detail="not found")
    return report(db, settings) | {"plans": {plan.id: asdict(plan) for plan in PLANS.values()}}
