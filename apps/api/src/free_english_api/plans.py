"""The plans. The course is free for everyone; practising with the agents is the premium plan.

The limits live here, in code, so every change to them is reviewed and versioned like any other rule.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy.orm import Session

from free_english_api.db import Subscription, User, aware, now


@dataclass(frozen=True, slots=True)
class Plan:
    id: str
    name: str
    agents: bool
    messages_per_day: int = 0  # learner messages to any agent, UTC day
    tokens_per_month: int = 0  # input + output tokens, UTC calendar month
    conversations_per_day: int = 0
    turns_per_conversation: int = 0  # learner messages in one conversation
    input_chars: int = 0  # longest learner message
    history_turns: int = 12  # how many past messages the agent sees: bounds the tokens of each call


FREE = Plan(id="free", name="Gratis", agents=False)
PREMIUM = Plan(
    id="premium",
    name="Premium",
    agents=True,
    messages_per_day=80,
    tokens_per_month=600_000,
    conversations_per_day=20,
    turns_per_conversation=60,
    input_chars=800,
)
PLANS = {plan.id: plan for plan in (FREE, PREMIUM)}

# Stripe statuses that keep the plan; past_due keeps it while Stripe retries the card.
LIVE_STATUSES = {"active", "trialing", "past_due", "manual"}
# A safety net if a webhook is lost: a paid period stops counting this long after its end.
GRACE = timedelta(days=7)


def subscription_of(db: Session, user: User) -> Subscription | None:
    return db.get(Subscription, user.id)


def plan_of(db: Session, user: User) -> Plan:
    """The plan in force now: premium only while the subscription is live (and its period not long over)."""
    sub = subscription_of(db, user)
    if sub is None or sub.plan not in PLANS or sub.status not in LIVE_STATUSES:
        return FREE
    if sub.status != "manual" and sub.current_period_end is not None and aware(sub.current_period_end) + GRACE < now():
        return FREE
    return PLANS[sub.plan]
