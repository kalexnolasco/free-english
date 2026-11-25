"""Accounts end to end against SQLite, a fake mailer and fake GitHub / Google servers."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from free_english_api import accounts
from free_english_api.db import Base, Database
from free_english_api.main import app
from free_english_api.settings import Settings, get_settings

REPO_CONTENT = Path(__file__).resolve().parents[3] / "content"
WEB = "http://localhost:4321"


class FakeMailer:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str, str]] = []

    def send(self, to: str, subject: str, text: str) -> None:
        self.sent.append((to, subject, text))

    def last_link(self) -> str:
        return re.search(r"http\S+", self.sent[-1][2]).group(0)


def fake_providers(request: httpx.Request) -> httpx.Response:
    url = str(request.url)
    if url.startswith(accounts.OAUTH["github"]["token"]) or url.startswith(accounts.OAUTH["google"]["token"]):
        code = parse_qs(request.content.decode())["code"][0]
        return httpx.Response(200, json={"access_token": f"at-{code}"} if code != "bad" else {"error": "bad"})
    if url == "https://api.github.com/user":
        return httpx.Response(200, json={"id": 42, "login": "octo", "name": "Octo Cat"})
    if url == "https://api.github.com/user/emails":
        return httpx.Response(
            200,
            json=[
                {"email": "old@example.com", "primary": False, "verified": False},
                {"email": "Ana@Example.com", "primary": True, "verified": True},
            ],
        )
    if url == "https://openidconnect.googleapis.com/v1/userinfo":
        return httpx.Response(200, json={"sub": "g-7", "email": "ana@example.com", "email_verified": True, "name": "Ana"})
    return httpx.Response(404)


@pytest.fixture
def mailer() -> FakeMailer:
    return FakeMailer()


@pytest.fixture
def client(mailer: FakeMailer):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    database = Database(engine)
    settings = Settings(
        content_dir=REPO_CONTENT,
        database_url="sqlite://",
        web_url=WEB,
        api_url="http://testserver",
        github_client_id="gh-id",
        github_client_secret="gh-not-real",
        google_client_id="go-id",
        google_client_secret="go-not-real",
        smtp_host="mail.invalid",
    )

    def http():
        with httpx.Client(transport=httpx.MockTransport(fake_providers)) as c:
            yield c

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[accounts.get_db] = database.session
    app.dependency_overrides[accounts.get_mailer] = lambda: mailer
    app.dependency_overrides[accounts.get_http] = http
    yield TestClient(app, follow_redirects=False)
    app.dependency_overrides.clear()


def email_sign_in(client: TestClient, mailer: FakeMailer, email: str = "ana@example.com") -> None:
    assert client.post("/auth/email/start", json={"email": email}).status_code == 202
    response = client.get(mailer.last_link().replace("http://testserver", ""))
    assert response.status_code == 303
    assert response.headers["location"] == f"{WEB}/cuenta/?entrado=1"


def oauth_sign_in(client: TestClient, provider: str, code: str = "ok") -> httpx.Response:
    start = client.get(f"/auth/{provider}/start")
    assert start.status_code == 303
    state = parse_qs(urlparse(start.headers["location"]).query)["state"][0]
    return client.get(f"/auth/{provider}/callback", params={"code": code, "state": state})


def test_providers(client):
    assert client.get("/auth/providers").json() == {"github": True, "google": True, "email": True}


def test_not_signed_in(client):
    assert client.get("/me").status_code == 401
    assert client.get("/me/progress").status_code == 401


def test_email_link_signs_in_once(client, mailer):
    email_sign_in(client, mailer)
    me = client.get("/me").json()
    assert me["email"] == "ana@example.com"
    assert me["providers"] == ["email"]
    # The same link cannot be used twice.
    client.cookies.clear()
    reused = client.get(mailer.last_link().replace("http://testserver", ""))
    assert reused.headers["location"] == f"{WEB}/cuenta/?error=enlace"
    assert client.get("/me").status_code == 401


def test_email_start_is_rate_limited_and_does_not_leak(client, mailer):
    for _ in range(3):
        assert client.post("/auth/email/start", json={"email": "ANA@example.com "}).json() == {"status": "sent"}
    assert len(mailer.sent) == 1
    assert mailer.sent[0][0] == "ana@example.com"
    assert client.post("/auth/email/start", json={"email": "not-an-address"}).status_code == 422


def test_foreign_origin_is_refused(client):
    response = client.post("/auth/email/start", json={"email": "a@b.co"}, headers={"Origin": "https://evil.example"})
    assert response.status_code == 403


def test_github_and_google_meet_in_one_account(client, mailer):
    assert oauth_sign_in(client, "github").headers["location"] == f"{WEB}/cuenta/?entrado=1"
    first = client.get("/me").json()
    assert first["email"] == "ana@example.com"
    assert first["name"] == "Octo Cat"
    client.cookies.clear()
    oauth_sign_in(client, "google")
    client.cookies.clear()
    email_sign_in(client, mailer)
    assert client.get("/me").json()["providers"] == ["email", "github", "google"]


def test_oauth_state_must_match(client):
    client.get("/auth/github/start")
    response = client.get("/auth/github/callback", params={"code": "ok", "state": "forged"})
    assert response.headers["location"] == f"{WEB}/cuenta/?error=cancelado"
    assert client.get("/me").status_code == 401


def test_oauth_provider_error(client):
    assert oauth_sign_in(client, "google", code="bad").headers["location"] == f"{WEB}/cuenta/?error=google"


def test_progress_merges_and_never_removes(client, mailer):
    email_sign_in(client, mailer)
    merged = client.post("/me/progress", json={"heard": {"a1-greetings": ["hello", "bye"]}}).json()
    assert merged["heard"] == {"a1-greetings": ["hello", "bye"]}
    merged = client.post("/me/progress", json={"heard": {"a1-greetings": ["hello"]}, "passed": {"a1-numbers": ["ex-1"]}}).json()
    assert merged == {"heard": {"a1-greetings": ["hello", "bye"]}, "passed": {"a1-numbers": ["ex-1"]}}
    assert client.get("/me/progress").json() == merged


def test_logout(client, mailer):
    email_sign_in(client, mailer)
    assert client.post("/auth/logout").status_code == 204
    assert client.get("/me").status_code == 401


def test_export_and_delete(client, mailer):
    email_sign_in(client, mailer)
    client.post("/me/progress", json={"passed": {"a1-can": ["ex-2"]}})
    exported = client.get("/me/export")
    assert "attachment" in exported.headers["content-disposition"]
    assert exported.json()["progress"]["passed"] == {"a1-can": ["ex-2"]}
    assert client.delete("/me").status_code == 204
    # Signing in again starts from nothing.
    client.cookies.clear()
    mailer.sent.clear()
    email_sign_in(client, mailer, "other@example.com")
    assert client.get("/me/progress").json() == {"heard": {}, "passed": {}}


def test_without_database_accounts_are_off(client):
    app.dependency_overrides.pop(accounts.get_db)
    app.dependency_overrides[get_settings] = lambda: Settings(content_dir=REPO_CONTENT)
    assert client.get("/me").status_code == 503
    assert client.get("/auth/providers").json() == {"github": False, "google": False, "email": False}
