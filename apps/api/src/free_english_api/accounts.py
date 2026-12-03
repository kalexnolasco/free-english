"""Accounts: optional, free, and only what the history needs.

Three ways in, all ending in a verified e-mail address: GitHub (OAuth), Google (OpenID Connect) and a single-use
link sent by mail (no passwords to store or leak). Two ways with the same address meet in one account. A signed-in
browser carries an HttpOnly cookie; the database keeps only its SHA-256.
"""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import timedelta
from functools import lru_cache
from typing import Annotated, Literal
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from free_english_api.db import (
    AgentRun,
    Conversation,
    Database,
    EmailLink,
    Identity,
    LoginSession,
    Message,
    ProgressItem,
    Subscription,
    User,
    aware,
    make_engine,
    now,
)
from free_english_api.mail import Mailer, SmtpMailer, sign_in_mail
from free_english_api.settings import Settings, get_settings

SESSION_COOKIE = "fe_session"
STATE_COOKIE = "fe_oauth"
SESSION_DAYS = 90
LINK_MINUTES = 15
LINK_COOLDOWN = timedelta(seconds=60)
KINDS = ("heard", "passed")
MAX_ITEMS = 5000

Provider = Literal["github", "google"]

OAUTH = {
    "github": {
        "authorize": "https://github.com/login/oauth/authorize",
        "token": "https://github.com/login/oauth/access_token",
        "scope": "read:user user:email",
    },
    "google": {
        "authorize": "https://accounts.google.com/o/oauth2/v2/auth",
        "token": "https://oauth2.googleapis.com/token",
        "scope": "openid email profile",
    },
}


# --- dependencies (overridden in tests) -------------------------------------------------------------------------


@lru_cache
def _database(url: str) -> Database:
    return Database(make_engine(url))


def get_db(settings: Annotated[Settings, Depends(get_settings)]):
    if not settings.database_url:
        raise HTTPException(status_code=503, detail="accounts are not configured on this server")
    yield from _database(settings.database_url).session()


def get_mailer(settings: Annotated[Settings, Depends(get_settings)]) -> Mailer:
    return SmtpMailer(settings)


def get_http():
    with httpx.Client(timeout=15, headers={"User-Agent": "free-english"}) as client:
        yield client


Db = Annotated[Session, Depends(get_db)]
Config = Annotated[Settings, Depends(get_settings)]

router = APIRouter()


# --- helpers ----------------------------------------------------------------------------------------------------


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def same_origin_only(request: Request, settings: Config) -> None:
    """Browsers send Origin on cross-site POST/DELETE; refuse any that is not our web app (CSRF)."""
    origin = request.headers.get("origin")
    if origin and origin.rstrip("/") not in {settings.web_url, settings.api_url}:
        raise HTTPException(status_code=403, detail="origin not allowed")


def enabled(settings: Settings) -> dict[str, bool]:
    return {
        "github": bool(settings.github_client_id and settings.github_client_secret),
        "google": bool(settings.google_client_id and settings.google_client_secret),
        "email": bool(settings.smtp_host),
    }


def sign_in(db: Session, provider: str, subject: str, email: str, name: str) -> User:
    """Find the learner by this login, else by the verified address, else create them; link the login."""
    email = email.strip().lower()
    identity = db.scalar(select(Identity).where(Identity.provider == provider, Identity.subject == subject))
    if identity:
        user = db.get(User, identity.user_id)
        assert user is not None
        return user
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email, name=name[:120])
        db.add(user)
        db.flush()
    elif not user.name and name:
        user.name = name[:120]
    db.add(Identity(user_id=user.id, provider=provider, subject=subject))
    return user


def start_session(db: Session, user: User, response: Response, settings: Settings) -> None:
    db.execute(delete(LoginSession).where(LoginSession.expires_at < now()))  # housekeeping, cheap
    value = secrets.token_urlsafe(32)
    db.add(LoginSession(digest=digest(value), user_id=user.id, expires_at=now() + timedelta(days=SESSION_DAYS)))
    db.commit()
    response.set_cookie(
        SESSION_COOKIE,
        value,
        max_age=SESSION_DAYS * 86400,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


def current_user(db: Db, fe_session: Annotated[str | None, Cookie()] = None) -> User:
    if not fe_session:
        raise HTTPException(status_code=401, detail="not signed in")
    row = db.get(LoginSession, digest(fe_session))
    if row is None or aware(row.expires_at) < now():
        raise HTTPException(status_code=401, detail="not signed in")
    user = db.get(User, row.user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="not signed in")
    return user


Me = Annotated[User, Depends(current_user)]


def to_account(settings: Settings, path: str = "/cuenta/", **query: str) -> RedirectResponse:
    suffix = f"?{urlencode(query)}" if query else ""
    return RedirectResponse(f"{settings.web_url}{path}{suffix}", status_code=303)


# --- which ways in ----------------------------------------------------------------------------------------------


@router.get("/auth/providers")
def providers(settings: Config) -> dict[str, bool]:
    return enabled(settings)


# --- e-mail link ------------------------------------------------------------------------------------------------


class EmailStart(BaseModel):
    email: str = Field(min_length=3, max_length=320)

    @field_validator("email")
    @classmethod
    def looks_like_email(cls, value: str) -> str:
        value = value.strip().lower()
        local, _, domain = value.partition("@")
        if not local or "." not in domain or " " in value or domain.startswith(".") or domain.endswith("."):
            raise ValueError("not an e-mail address")
        return value


@router.post("/auth/email/start", status_code=202, dependencies=[Depends(same_origin_only)])
def email_start(body: EmailStart, db: Db, settings: Config, background: BackgroundTasks, mailer: Annotated[Mailer, Depends(get_mailer)]) -> dict[str, str]:
    """Always answers the same, so nobody can learn which addresses have an account."""
    if not enabled(settings)["email"]:
        raise HTTPException(status_code=503, detail="sign-in by e-mail is not configured")
    db.execute(delete(EmailLink).where(EmailLink.expires_at < now() - timedelta(days=1)))  # housekeeping
    recent = db.scalar(select(EmailLink).where(EmailLink.email == body.email).order_by(EmailLink.created_at.desc()).limit(1))
    if recent is None or aware(recent.created_at) < now() - LINK_COOLDOWN:
        value = secrets.token_urlsafe(32)
        db.add(EmailLink(digest=digest(value), email=body.email, expires_at=now() + timedelta(minutes=LINK_MINUTES)))
        db.commit()
        subject, text = sign_in_mail(f"{settings.api_url}/auth/email/verify?{urlencode({'code': value})}")
        background.add_task(mailer.send, body.email, subject, text)
    return {"status": "sent"}


@router.get("/auth/email/verify")
def email_verify(code: str, db: Db, settings: Config) -> RedirectResponse:
    link = db.get(EmailLink, digest(code))
    if link is None or link.used or aware(link.expires_at) < now():
        return to_account(settings, error="enlace")
    link.used = True
    user = sign_in(db, "email", link.email, link.email, "")
    response = to_account(settings, entrado="1")
    start_session(db, user, response, settings)
    return response


# --- GitHub and Google ------------------------------------------------------------------------------------------


def client_of(settings: Settings, provider: Provider) -> tuple[str, str]:
    if not enabled(settings)[provider]:
        raise HTTPException(status_code=404, detail=f"{provider} sign-in is not configured")
    if provider == "github":
        return settings.github_client_id or "", settings.github_client_secret or ""
    return settings.google_client_id or "", settings.google_client_secret or ""


def callback_url(settings: Settings, provider: Provider) -> str:
    return f"{settings.api_url}/auth/{provider}/callback"


@router.get("/auth/{provider}/start")
def oauth_start(provider: Provider, settings: Config) -> RedirectResponse:
    client_id, _ = client_of(settings, provider)
    state = secrets.token_urlsafe(24)
    query = {
        "client_id": client_id,
        "redirect_uri": callback_url(settings, provider),
        "scope": OAUTH[provider]["scope"],
        "state": state,
    }
    if provider == "google":
        query |= {"response_type": "code", "prompt": "select_account"}
    response = RedirectResponse(f"{OAUTH[provider]['authorize']}?{urlencode(query)}", status_code=303)
    response.set_cookie(
        STATE_COOKIE,
        f"{provider}:{state}",
        max_age=600,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/auth",
    )
    return response


def github_profile(http: httpx.Client, settings: Settings, code: str) -> tuple[str, str, str]:
    client_id, client_secret = client_of(settings, "github")
    reply = http.post(
        OAUTH["github"]["token"],
        data={
            "client_id": client_id,
            "client_secret": client_secret,
            "code": code,
            "redirect_uri": callback_url(settings, "github"),
        },
        headers={"Accept": "application/json"},
    ).json()
    access = reply.get("access_token")
    if not access:
        raise ValueError("no access token")
    headers = {"Authorization": f"Bearer {access}", "Accept": "application/vnd.github+json"}
    user = http.get("https://api.github.com/user", headers=headers).json()
    emails = http.get("https://api.github.com/user/emails", headers=headers).json()
    verified = [e for e in emails if e.get("verified")]
    primary = next((e for e in verified if e.get("primary")), verified[0] if verified else None)
    if primary is None:
        raise ValueError("no verified e-mail")
    return str(user["id"]), primary["email"], user.get("name") or user.get("login") or ""


def google_profile(http: httpx.Client, settings: Settings, code: str) -> tuple[str, str, str]:
    client_id, client_secret = client_of(settings, "google")
    reply = http.post(
        OAUTH["google"]["token"],
        data={
            "client_id": client_id,
            "client_secret": client_secret,
            "code": code,
            "redirect_uri": callback_url(settings, "google"),
            "grant_type": "authorization_code",
        },
    ).json()
    access = reply.get("access_token")
    if not access:
        raise ValueError("no access token")
    info = http.get("https://openidconnect.googleapis.com/v1/userinfo", headers={"Authorization": f"Bearer {access}"}).json()
    if not info.get("email_verified") or not info.get("email"):
        raise ValueError("no verified e-mail")
    return str(info["sub"]), info["email"], info.get("name") or ""


@router.get("/auth/{provider}/callback")
def oauth_callback(
    provider: Provider,
    db: Db,
    settings: Config,
    http: Annotated[httpx.Client, Depends(get_http)],
    code: str | None = None,
    state: str | None = None,
    fe_oauth: Annotated[str | None, Cookie()] = None,
) -> RedirectResponse:
    if not code or not state or not fe_oauth or not secrets.compare_digest(fe_oauth, f"{provider}:{state}"):
        return to_account(settings, error="cancelado")
    try:
        profile = github_profile if provider == "github" else google_profile
        subject, email, name = profile(http, settings, code)
    except (ValueError, KeyError, httpx.HTTPError):
        return to_account(settings, error=provider)
    user = sign_in(db, provider, subject, email, name)
    response = to_account(settings, entrado="1")
    response.delete_cookie(STATE_COOKIE, path="/auth")
    start_session(db, user, response, settings)
    return response


@router.post("/auth/logout", status_code=204, dependencies=[Depends(same_origin_only)])
def logout(response: Response, db: Db, settings: Config, fe_session: Annotated[str | None, Cookie()] = None) -> None:
    if fe_session:
        db.execute(delete(LoginSession).where(LoginSession.digest == digest(fe_session)))
        db.commit()
    response.delete_cookie(SESSION_COOKIE, path="/", secure=settings.cookie_secure, samesite="lax")


# --- the learner ------------------------------------------------------------------------------------------------


class Account(BaseModel):
    email: str
    name: str
    providers: list[str]
    created_at: str


@router.get("/me")
def me(user: Me, db: Db) -> Account:
    providers = sorted(set(db.scalars(select(Identity.provider).where(Identity.user_id == user.id))))
    return Account(email=user.email, name=user.name, providers=providers, created_at=aware(user.created_at).isoformat())


Progress = dict[str, dict[str, list[str]]]


class ProgressIn(BaseModel):
    heard: dict[str, list[str]] = Field(default_factory=dict)
    passed: dict[str, list[str]] = Field(default_factory=dict)


def read_progress(db: Session, user: User) -> Progress:
    progress: Progress = {kind: {} for kind in KINDS}
    rows = db.scalars(select(ProgressItem).where(ProgressItem.user_id == user.id).order_by(ProgressItem.created_at))
    for row in rows:
        progress.setdefault(row.kind, {}).setdefault(row.lesson, []).append(row.item)
    return progress


@router.get("/me/progress")
def get_progress(user: Me, db: Db) -> Progress:
    return read_progress(db, user)


@router.post("/me/progress", dependencies=[Depends(same_origin_only)])
def merge_progress(body: ProgressIn, user: Me, db: Db) -> Progress:
    """Adds what the browser has and the account lacks; nothing is ever removed this way. Returns the union."""
    incoming = [(kind, lesson, item) for kind in KINDS for lesson, items in getattr(body, kind).items() for item in items if 0 < len(lesson) <= 80 and 0 < len(item) <= 200]
    if len(incoming) > MAX_ITEMS:
        raise HTTPException(status_code=413, detail="too many items")
    have = {(r.kind, r.lesson, r.item) for r in db.scalars(select(ProgressItem).where(ProgressItem.user_id == user.id))}
    for kind, lesson, item in dict.fromkeys(incoming):
        if (kind, lesson, item) not in have:
            db.add(ProgressItem(user_id=user.id, kind=kind, lesson=lesson, item=item))
    db.commit()
    return read_progress(db, user)


@router.get("/me/export")
def export(user: Me, db: Db) -> Response:
    """Everything we keep about the learner, as one JSON file."""
    conversations = db.scalars(select(Conversation).where(Conversation.user_id == user.id).order_by(Conversation.created_at)).all()
    sub = db.get(Subscription, user.id)
    data = {
        "account": me(user, db).model_dump(),
        "progress": read_progress(db, user),
        "plan": {"plan": sub.plan, "status": sub.status} if sub else {"plan": "free"},
        "conversations": [
            {
                "agent": c.agent,
                "level": c.level,
                "lesson": c.lesson,
                "scenario": c.scenario,
                "created_at": aware(c.created_at).isoformat(),
                "turns": [{"role": m.role, "text": m.text} for m in db.scalars(select(Message).where(Message.conversation_id == c.id).order_by(Message.id))],
            }
            for c in conversations
        ],
        "exported_at": now().isoformat(),
    }
    return Response(
        content=json.dumps(data, ensure_ascii=False, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="free-english-mis-datos.json"'},
    )


@router.delete("/me", status_code=204, dependencies=[Depends(same_origin_only)])
def delete_me(user: Me, db: Db, response: Response, settings: Config) -> None:
    from free_english_api.billing import cancel_for_deleted_account  # billing imports this module

    cancel_for_deleted_account(db, settings, user)
    conversations = select(Conversation.id).where(Conversation.user_id == user.id)
    db.execute(delete(Message).where(Message.conversation_id.in_(conversations)))
    # The ledger keeps the month's spend right, without the learner.
    db.execute(update(AgentRun).where(AgentRun.user_id == user.id).values(user_id=None))
    for table in (Conversation, Subscription, ProgressItem, LoginSession, Identity):
        db.execute(delete(table).where(table.user_id == user.id))
    db.execute(delete(EmailLink).where(EmailLink.email == user.email))
    db.delete(user)
    db.commit()
    response.delete_cookie(SESSION_COOKIE, path="/", secure=settings.cookie_secure, samesite="lax")
