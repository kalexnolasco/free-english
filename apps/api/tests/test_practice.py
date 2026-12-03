"""Premium practice end to end: plans, the agents (local fake model), governance limits and Stripe webhooks."""

from __future__ import annotations

import dataclasses
import re
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.pool import StaticPool

from free_english_api import accounts, billing
from free_english_api.agents.graph import run_turn
from free_english_api.db import AgentRun, Base, Database, Subscription, User, now
from free_english_api.governance import grant, report
from free_english_api.main import app
from free_english_api.settings import Settings, get_settings

REPO_CONTENT = Path(__file__).resolve().parents[3] / "content"
WEB = "http://localhost:4321"


class FakeMailer:
    def __init__(self) -> None:
        self.sent: list[str] = []

    def send(self, to: str, subject: str, text: str) -> None:
        self.sent.append(text)


def sign_in(client: TestClient, mailer: FakeMailer, email: str = "ana@example.com") -> None:
    assert client.post("/auth/email/start", json={"email": email}).status_code == 202
    link = re.search(r"http\S+", mailer.sent[-1]).group(0).replace("http://testserver", "")
    assert client.get(link).status_code == 303


class FakePayments:
    def __init__(self) -> None:
        self.cancelled: list[str] = []
        self.next_event: dict | None = None

    def checkout(self, user, customer):
        return f"https://checkout.example/{user.id}"

    def portal(self, customer):
        return f"https://portal.example/{customer}"

    def subscription(self, subscription_id):
        return {"id": subscription_id, "customer": "cus_1", "status": "active", "items": {"data": [{"current_period_end": int((now() + timedelta(days=30)).timestamp())}]}}

    def cancel(self, subscription_id):
        self.cancelled.append(subscription_id)

    def event(self, payload, signature):
        if signature != "good":
            raise ValueError("bad signature")
        return self.next_event


@pytest.fixture
def world(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    database = Database(engine)
    mailer = FakeMailer()
    payments = FakePayments()
    state = {
        "settings": Settings(
            content_dir=REPO_CONTENT,
            database_url="sqlite://",
            web_url=WEB,
            api_url="http://testserver",
            smtp_host="mail.invalid",
            stripe_api_key="test-key",
            stripe_webhook_key="test-hook",
            stripe_price_id="price_test",
            admin_emails=("boss@example.com",),
        )
    }
    app.dependency_overrides[get_settings] = lambda: state["settings"]
    app.dependency_overrides[accounts.get_db] = database.session
    app.dependency_overrides[accounts.get_mailer] = lambda: mailer
    app.dependency_overrides[billing.get_payments] = lambda: payments
    monkeypatch.setattr(billing, "_payments", lambda settings: payments)
    client = TestClient(app, follow_redirects=False)

    class World:
        def __init__(self):
            self.client, self.mailer, self.payments, self.state = client, mailer, payments, state

        def set(self, **changes):
            self.state["settings"] = dataclasses.replace(self.state["settings"], **changes)

        def db(self):
            return next(database.session())

        def premium(self, email="ana@example.com"):
            with next(database.session()) as db:
                assert grant(db, email, "premium") == "premium granted"

    yield World()
    app.dependency_overrides.clear()


def start(client: TestClient, **body) -> dict:
    reply = client.post("/practice/conversations", json={"agent": "charla", "level": "A2", **body})
    assert reply.status_code == 201, reply.text
    return reply.json()


def test_catalogue_is_public(world):
    catalogue = world.client.get("/agents").json()
    assert {a["id"] for a in catalogue["agents"]} == {"charla", "situaciones", "leccion", "corrector"}
    assert any(s["id"] == "entrevista" and s["min_level"] == "B1" for s in catalogue["scenarios"])


def test_free_plan_cannot_use_agents_but_keeps_the_course(world):
    sign_in(world.client, world.mailer)
    plan = world.client.get("/me/plan").json()
    assert plan["plan"] == "free" and plan["can_subscribe"] and plan["model_is_fake"]
    refused = world.client.post("/practice/conversations", json={"agent": "charla", "level": "A1"})
    assert refused.status_code == 402
    assert refused.json()["detail"]["reason"] == "plan"
    assert world.client.get("/lessons/a1-greetings").status_code == 200
    with world.db() as db:
        assert db.scalar(select(AgentRun.outcome)) == "plan"


def test_premium_turn_runs_the_graph_and_fills_the_ledger(world):
    sign_in(world.client, world.mailer)
    world.premium()
    conversation = start(world.client)
    out = world.client.post(f"/practice/conversations/{conversation['id']}/turns", json={"text": "I have 20 years and I like football"})
    assert out.status_code == 200, out.text
    body = out.json()
    assert "Modelo de prueba" in body["reply"]
    assert body["feedback"] and "to be" in body["feedback"]
    assert body["usage"]["messages_today"] == 1 and body["usage"]["tokens_this_month"] > 0
    turns = world.client.get(f"/practice/conversations/{conversation['id']}").json()["turns"]
    assert [t["role"] for t in turns] == ["learner", "agent", "feedback"]
    with world.db() as db:
        run = db.scalar(select(AgentRun).where(AgentRun.outcome == "ok"))
        assert run.model == "local/practice-fake" and run.cost_usd == 0 and run.input_tokens > 0


def test_corrector_has_no_coach_and_lesson_agent_needs_a_lesson(world):
    sign_in(world.client, world.mailer)
    world.premium()
    corrector = start(world.client, agent="corrector")
    body = world.client.post(f"/practice/conversations/{corrector['id']}/turns", json={"text": "I have 20 years"}).json()
    assert body["feedback"] is None
    assert world.client.post("/practice/conversations", json={"agent": "leccion", "level": "A1"}).status_code == 422
    assert start(world.client, agent="leccion", level="A1", lesson="a1-food")["lesson"] == "a1-food"


def test_scenarios_respect_the_level(world):
    sign_in(world.client, world.mailer)
    world.premium()
    assert world.client.post("/practice/conversations", json={"agent": "situaciones", "level": "A1", "scenario": "entrevista"}).status_code == 422
    assert start(world.client, agent="situaciones", level="B1", scenario="entrevista")["scenario"] == "entrevista"


def test_guard_stops_empty_and_long_messages_without_cost(world):
    sign_in(world.client, world.mailer)
    world.premium()
    conversation = start(world.client)
    url = f"/practice/conversations/{conversation['id']}/turns"
    assert world.client.post(url, json={"text": "   "}).json()["detail"]["reason"] == "empty"
    assert world.client.post(url, json={"text": "a" * 900}).json()["detail"]["reason"] == "too_long"
    with world.db() as db:
        assert db.scalar(select(func.sum(AgentRun.input_tokens))) == 0


def test_daily_limit_monthly_budget_and_kill_switch(world, monkeypatch):
    from free_english_api import plans

    sign_in(world.client, world.mailer)
    world.premium()
    conversation = start(world.client)
    url = f"/practice/conversations/{conversation['id']}/turns"
    monkeypatch.setitem(plans.PLANS, "premium", dataclasses.replace(plans.PREMIUM, messages_per_day=2))
    assert world.client.post(url, json={"text": "Hello"}).status_code == 200
    assert world.client.post(url, json={"text": "Hello again"}).status_code == 200
    limited = world.client.post(url, json={"text": "One more"})
    assert limited.status_code == 429 and limited.json()["detail"]["reason"] == "limit_day"

    monkeypatch.setitem(plans.PLANS, "premium", plans.PREMIUM)
    with world.db() as db:
        db.add(AgentRun(agent="charla", outcome="ok", cost_usd=25.0))
        db.commit()
    assert world.client.post(url, json={"text": "Hi"}).json()["detail"]["reason"] == "budget"

    world.set(agents_monthly_budget_usd=100.0, agents_enabled=False)
    assert world.client.post(url, json={"text": "Hi"}).status_code == 503
    world.set(agents_enabled=True, agents_disabled=("charla",))
    assert world.client.post(url, json={"text": "Hi"}).json()["detail"]["reason"] == "disabled"


def test_turns_and_conversations_per_day(world, monkeypatch):
    from free_english_api import plans

    sign_in(world.client, world.mailer)
    world.premium()
    monkeypatch.setitem(plans.PLANS, "premium", dataclasses.replace(plans.PREMIUM, turns_per_conversation=1, conversations_per_day=1))
    conversation = start(world.client)
    url = f"/practice/conversations/{conversation['id']}/turns"
    assert world.client.post(url, json={"text": "Hello"}).status_code == 200
    assert world.client.post(url, json={"text": "Hello"}).json()["detail"]["reason"] == "turns"
    assert world.client.post("/practice/conversations", json={"agent": "charla", "level": "A1"}).json()["detail"]["reason"] == "conversations"


def test_conversations_are_private(world):
    sign_in(world.client, world.mailer)
    world.premium()
    conversation = start(world.client)
    world.client.post("/auth/logout")
    sign_in(world.client, world.mailer, "luis@example.com")
    assert world.client.get(f"/practice/conversations/{conversation['id']}").status_code == 404
    assert world.client.post(f"/practice/conversations/{conversation['id']}/turns", json={"text": "hi"}).status_code in (402, 404)


def test_stripe_checkout_and_webhooks(world):
    sign_in(world.client, world.mailer)
    link = world.client.post("/billing/checkout").json()["url"]
    assert link.startswith("https://checkout.example/")
    uid = link.rsplit("/", 1)[1]

    assert world.client.post("/billing/webhook", content=b"{}", headers={"stripe-signature": "bad"}).status_code == 400
    world.payments.next_event = {"id": "evt_1", "type": "checkout.session.completed", "data": {"object": {"client_reference_id": uid, "subscription": "sub_1"}}}
    assert world.client.post("/billing/webhook", content=b"{}", headers={"stripe-signature": "good"}).json() == {"status": "ok"}
    assert world.client.post("/billing/webhook", content=b"{}", headers={"stripe-signature": "good"}).json() == {"status": "duplicate"}
    plan = world.client.get("/me/plan").json()
    assert plan["plan"] == "premium" and plan["status"] == "active" and plan["can_manage"] and not plan["can_subscribe"]
    assert world.client.post("/billing/checkout").status_code == 409
    assert world.client.post("/billing/portal").json()["url"] == "https://portal.example/cus_1"

    world.payments.next_event = {"id": "evt_2", "type": "customer.subscription.deleted", "data": {"object": {"id": "sub_1", "customer": "cus_1", "status": "canceled"}}}
    world.client.post("/billing/webhook", content=b"{}", headers={"stripe-signature": "good"})
    assert world.client.get("/me/plan").json()["plan"] == "free"


def test_billing_off_without_stripe_settings(world):
    world.set(stripe_api_key=None)
    app.dependency_overrides.pop(billing.get_payments)
    sign_in(world.client, world.mailer)
    assert world.client.get("/me/plan").json()["can_subscribe"] is False
    assert world.client.post("/billing/checkout").status_code == 503


def test_deleting_the_account_cancels_stripe_and_keeps_an_anonymous_ledger(world):
    sign_in(world.client, world.mailer)
    with world.db() as db:
        user = db.scalar(select(User))
        db.add(Subscription(user_id=user.id, plan="premium", status="active", stripe_subscription_id="sub_9", stripe_customer_id="cus_9", current_period_end=now() + timedelta(days=3)))
        db.commit()
    conversation = start(world.client)
    world.client.post(f"/practice/conversations/{conversation['id']}/turns", json={"text": "Hello"})
    exported = world.client.get("/me/export").json()
    assert exported["plan"]["plan"] == "premium" and exported["conversations"][0]["turns"]
    assert world.client.delete("/me").status_code == 204
    assert world.payments.cancelled == ["sub_9"]
    with world.db() as db:
        assert db.scalar(select(func.count()).select_from(User)) == 0
        runs = db.scalars(select(AgentRun)).all()
        assert runs and all(run.user_id is None for run in runs)


def test_governance_report_is_for_admins_only(world):
    sign_in(world.client, world.mailer)
    assert world.client.get("/admin/governance").status_code == 404
    world.client.post("/auth/logout")
    sign_in(world.client, world.mailer, "boss@example.com")
    data = world.client.get("/admin/governance").json()
    assert data["budget_usd"] == 20.0 and "premium" in data["plans"]
    with world.db() as db:
        assert report(db, world.state["settings"])["spend_usd"] == 0


def test_graph_alone_keeps_the_agent_on_its_job():
    settings = Settings(content_dir=REPO_CONTENT)
    state = run_turn(settings, {"agent": "situaciones", "level": "B1", "scenario": "hotel", "history": [("learner", "Hi"), ("agent", "Welcome!")], "text": "I have a booking", "max_chars": 800})
    assert state["refused"] is None and state["reply"] and state["model"] == "local/practice-fake"
