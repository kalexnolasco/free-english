"""Agent governance: who may use which agent, how much, and what it all costs.

Before a turn, `refusal()` applies the rules in order and names the first one that stops it:
  disabled   the kill switch is off, or this agent is switched off (settings)
  plan       the learner's plan has no agents (free)
  budget     all learners together have spent the month's budget (settings.agents_monthly_budget_usd)
  limit_day  the learner's messages today reached the plan's daily limit
  limit_month the learner's tokens this month reached the plan's monthly limit
After it, `record()` writes one ledger row (AgentRun) with the outcome, the model, the tokens and the cost. Refused
turns are recorded too, so the report shows what the limits stopped. The ledger never holds the text.

Command line (on the server: docker compose exec api python -m free_english_api.governance …):
  report                       this month: spend against budget, turns by outcome, by agent
  grant <email> premium|free   give or take the premium plan by hand (status "manual", no Stripe)
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from free_english_api.db import AgentRun, Conversation, Database, Subscription, User, make_engine, now
from free_english_api.plans import Plan
from free_english_api.settings import Settings, get_settings

REASONS = {
    "disabled": "La práctica con agentes está en pausa ahora mismo. Vuelve a intentarlo más tarde.",
    "plan": "Practicar con los agentes es parte del plan premium.",
    "budget": "Este mes se ha llegado al límite de uso de todos los agentes. Vuelve el día 1.",
    "limit_day": "Has llegado a tu límite de mensajes de hoy. Mañana tienes más.",
    "limit_month": "Has llegado a tu límite de uso de este mes.",
    "conversations": "Has empezado muchas conversaciones hoy. Sigue una de las que tienes.",
    "turns": "Esta conversación ya es muy larga. Empieza una nueva.",
    "empty": "Escribe algo para empezar.",
    "too_long": "El mensaje es demasiado largo. Escríbelo más corto.",
    "error": "El agente no ha podido contestar. Inténtalo otra vez.",
}


def day_start(moment: datetime | None = None) -> datetime:
    moment = moment or now()
    return moment.replace(hour=0, minute=0, second=0, microsecond=0)


def month_start(moment: datetime | None = None) -> datetime:
    return day_start(moment).replace(day=1)


def month_spend(db: Session) -> float:
    return float(db.scalar(select(func.coalesce(func.sum(AgentRun.cost_usd), 0.0)).where(AgentRun.created_at >= month_start())) or 0.0)


def messages_today(db: Session, user: User) -> int:
    return db.scalar(select(func.count()).where(AgentRun.user_id == user.id, AgentRun.outcome == "ok", AgentRun.created_at >= day_start())) or 0


def tokens_this_month(db: Session, user: User) -> int:
    total = select(func.coalesce(func.sum(AgentRun.input_tokens + AgentRun.output_tokens), 0)).where(AgentRun.user_id == user.id, AgentRun.created_at >= month_start())
    return int(db.scalar(total) or 0)


def conversations_today(db: Session, user: User) -> int:
    return db.scalar(select(func.count()).where(Conversation.user_id == user.id, Conversation.created_at >= day_start())) or 0


def refusal(db: Session, settings: Settings, user: User, plan: Plan, agent: str) -> str | None:
    """Why this learner may not talk to this agent now, or None."""
    if not settings.agents_enabled or agent in settings.agents_disabled:
        return "disabled"
    if not plan.agents:
        return "plan"
    if month_spend(db) >= settings.agents_monthly_budget_usd:
        return "budget"
    if messages_today(db, user) >= plan.messages_per_day:
        return "limit_day"
    if tokens_this_month(db, user) >= plan.tokens_per_month:
        return "limit_month"
    return None


def record(db: Session, user: User | None, agent: str, outcome: str, model: str = "", input_tokens: int = 0, output_tokens: int = 0, cost: float = 0.0) -> None:
    db.add(
        AgentRun(
            user_id=user.id if user else None,
            agent=agent,
            outcome=outcome,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost,
        )
    )
    db.commit()


@dataclass(frozen=True, slots=True)
class Usage:
    messages_today: int
    messages_per_day: int
    tokens_this_month: int
    tokens_per_month: int


def usage_of(db: Session, user: User, plan: Plan) -> Usage:
    return Usage(messages_today(db, user), plan.messages_per_day, tokens_this_month(db, user), plan.tokens_per_month)


def report(db: Session, settings: Settings) -> dict:
    """This month's governance picture. Counts only: no learner is named."""
    since = month_start()
    rows = db.execute(select(AgentRun.agent, AgentRun.outcome, func.count(), func.sum(AgentRun.input_tokens + AgentRun.output_tokens), func.sum(AgentRun.cost_usd)).where(AgentRun.created_at >= since).group_by(AgentRun.agent, AgentRun.outcome)).all()
    spend = month_spend(db)
    return {
        "month": since.strftime("%Y-%m"),
        "agents_enabled": settings.agents_enabled,
        "agents_disabled": list(settings.agents_disabled),
        "model": settings.agent_model if settings.agents_live else "local/practice-fake",
        "spend_usd": round(spend, 4),
        "budget_usd": settings.agents_monthly_budget_usd,
        "budget_used": round(spend / settings.agents_monthly_budget_usd, 4) if settings.agents_monthly_budget_usd else 1.0,
        "premium_learners": db.scalar(select(func.count()).select_from(Subscription).where(Subscription.plan == "premium")) or 0,
        "turns": [{"agent": a, "outcome": o, "count": n, "tokens": int(t or 0), "cost_usd": round(float(c or 0), 4)} for a, o, n, t, c in rows],
    }


def grant(db: Session, email: str, plan: str) -> str:
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    if user is None:
        return "no account with that address"
    sub = db.get(Subscription, user.id) or Subscription(user_id=user.id)
    if sub.stripe_subscription_id and sub.status != "manual":
        return "this account pays through Stripe; change it there"
    sub.plan, sub.status, sub.current_period_end = plan, "manual", None
    db.add(sub)
    db.commit()
    return f"{plan} granted"


def main(argv: list[str]) -> int:
    import json

    settings = get_settings()
    if not settings.database_url:
        print("FREE_ENGLISH_DATABASE_URL is not set", file=sys.stderr)
        return 2
    db = next(Database(make_engine(settings.database_url)).session())
    if argv[:1] == ["report"]:
        print(json.dumps(report(db, settings), indent=2))
        return 0
    if len(argv) == 3 and argv[0] == "grant" and argv[2] in ("premium", "free"):
        print(grant(db, argv[1], argv[2]))
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
