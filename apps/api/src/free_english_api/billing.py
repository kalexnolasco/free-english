"""The premium subscription through Stripe (test mode until the owner says otherwise).

The learner pays on Stripe's own pages (Checkout) and manages or cancels there too (Customer Portal): no card
ever reaches this server. Stripe tells us what happened through signed webhooks, and the Subscription row follows.
Without the three Stripe settings the premium plan is not sold, and the endpoints answer 503.
"""

from __future__ import annotations

from datetime import UTC, datetime
from functools import lru_cache
from typing import Annotated, Any, Protocol

import stripe
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from free_english_api.accounts import Config, Db, Me, same_origin_only
from free_english_api.db import StripeEvent, Subscription, User
from free_english_api.plans import LIVE_STATUSES
from free_english_api.settings import Settings

router = APIRouter()


class Payments(Protocol):
    """What we ask of Stripe; a fake stands in for it in tests."""

    def checkout(self, user: User, customer: str | None) -> str: ...
    def portal(self, customer: str) -> str: ...
    def subscription(self, subscription_id: str) -> dict[str, Any]: ...
    def cancel(self, subscription_id: str) -> None: ...
    def event(self, payload: bytes, signature: str) -> dict[str, Any]: ...


class StripePayments:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.client = stripe.StripeClient(settings.stripe_api_key or "")

    def checkout(self, user: User, customer: str | None) -> str:
        params: dict[str, Any] = {
            "mode": "subscription",
            "line_items": [{"price": self.settings.stripe_price_id, "quantity": 1}],
            "client_reference_id": user.id,
            "success_url": f"{self.settings.web_url}/practicar/?pago=ok",
            "cancel_url": f"{self.settings.web_url}/practicar/?pago=cancelado",
            "allow_promotion_codes": True,
        }
        if customer:
            params["customer"] = customer
        else:
            params["customer_email"] = user.email
        return self.client.v1.checkout.sessions.create(params=params).url or ""

    def portal(self, customer: str) -> str:
        return self.client.v1.billing_portal.sessions.create(params={"customer": customer, "return_url": f"{self.settings.web_url}/practicar/"}).url

    def subscription(self, subscription_id: str) -> dict[str, Any]:
        return self.client.v1.subscriptions.retrieve(subscription_id).to_dict()

    def cancel(self, subscription_id: str) -> None:
        self.client.v1.subscriptions.cancel(subscription_id)

    def event(self, payload: bytes, signature: str) -> dict[str, Any]:
        return stripe.Webhook.construct_event(payload, signature, self.settings.stripe_webhook_key).to_dict()


@lru_cache(maxsize=2)
def _payments(settings: Settings) -> StripePayments:
    return StripePayments(settings)


def get_payments(settings: Config) -> Payments:
    if not settings.billing:
        raise HTTPException(status_code=503, detail="billing is not configured")
    return _payments(settings)


Pay = Annotated[Payments, Depends(get_payments)]


def period_end(sub: dict[str, Any]) -> datetime | None:
    """Newer Stripe API versions keep the period on each item; older ones on the subscription."""
    stamp = sub.get("current_period_end")
    if stamp is None:
        items = (sub.get("items") or {}).get("data") or []
        stamp = max((item.get("current_period_end") or 0 for item in items), default=0) or None
    return datetime.fromtimestamp(stamp, UTC) if stamp else None


def apply(db: Session, row: Subscription, sub: dict[str, Any]) -> None:
    row.plan = "premium"
    row.status = str(sub.get("status") or "incomplete")
    row.stripe_subscription_id = sub.get("id")
    row.stripe_customer_id = sub.get("customer") if isinstance(sub.get("customer"), str) else row.stripe_customer_id
    row.current_period_end = period_end(sub)
    db.add(row)


class Link(BaseModel):
    url: str


@router.post("/billing/checkout", dependencies=[Depends(same_origin_only)])
def checkout(user: Me, db: Db, payments: Pay) -> Link:
    row = db.get(Subscription, user.id)
    if row and row.plan == "premium" and row.status in LIVE_STATUSES:
        raise HTTPException(status_code=409, detail="already premium")
    return Link(url=payments.checkout(user, row.stripe_customer_id if row else None))


@router.post("/billing/portal", dependencies=[Depends(same_origin_only)])
def portal(user: Me, db: Db, payments: Pay) -> Link:
    row = db.get(Subscription, user.id)
    if row is None or not row.stripe_customer_id:
        raise HTTPException(status_code=404, detail="no subscription")
    return Link(url=payments.portal(row.stripe_customer_id))


HANDLED = {"checkout.session.completed", "customer.subscription.created", "customer.subscription.updated", "customer.subscription.deleted"}


@router.post("/billing/webhook")
async def webhook(request: Request, db: Db, payments: Pay) -> dict[str, str]:
    """Stripe calls this; the signature proves it. Each event is applied once."""
    try:
        event = payments.event(await request.body(), request.headers.get("stripe-signature", ""))
    except Exception:
        raise HTTPException(status_code=400, detail="bad signature") from None
    kind = event.get("type", "")
    if kind not in HANDLED:
        return {"status": "ignored"}
    try:
        db.add(StripeEvent(id=event["id"], kind=kind))
        db.flush()
    except IntegrityError:
        db.rollback()
        return {"status": "duplicate"}
    obj = event["data"]["object"]
    if kind == "checkout.session.completed":
        user = db.get(User, obj.get("client_reference_id") or "")
        if user is None or not obj.get("subscription"):
            db.commit()
            return {"status": "no user"}
        row = db.get(Subscription, user.id) or Subscription(user_id=user.id)
        apply(db, row, payments.subscription(obj["subscription"]))
    else:
        row = db.scalar(select(Subscription).where(Subscription.stripe_subscription_id == obj.get("id"))) or db.scalar(select(Subscription).where(Subscription.stripe_customer_id == obj.get("customer")))
        if row is None:
            db.commit()
            return {"status": "unknown subscription"}
        apply(db, row, obj)
        if kind == "customer.subscription.deleted":
            row.status = "canceled"
    db.commit()
    return {"status": "ok"}


def cancel_for_deleted_account(db: Session, settings: Settings, user: User) -> None:
    """A deleted account must not go on paying. Called by DELETE /me before the rows go."""
    row = db.get(Subscription, user.id)
    if row and row.stripe_subscription_id and row.status in LIVE_STATUSES - {"manual"} and settings.billing:
        _payments(settings).cancel(row.stripe_subscription_id)
