"""Runtime settings, read from the environment (never from a committed file)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


def _find_content_dir(start: Path) -> Path:
    """Walk up from `start` to the monorepo's content/ directory."""
    for parent in (start, *start.parents):
        candidate = parent / "content" / "lessons"
        if candidate.is_dir():
            return parent / "content"
    raise FileNotFoundError("content/ not found; set FREE_ENGLISH_CONTENT_DIR")


def _env(name: str) -> str | None:
    return os.environ.get(f"FREE_ENGLISH_{name}") or None


def _list(raw: str | None) -> tuple[str, ...]:
    return tuple(part.strip() for part in (raw or "").split(",") if part.strip())


WEB_URL = "http://localhost:4321"
API_URL = "http://localhost:8000"
MAIL_FROM = "free english <no-reply@localhost>"


@dataclass(frozen=True, slots=True)
class Settings:
    content_dir: Path
    database_url: str | None = None
    # Where the web app and this API are served. Sign-in redirects go back to web_url.
    web_url: str = WEB_URL
    api_url: str = API_URL
    # OAuth apps: a provider is offered only when both values are set.
    github_client_id: str | None = None
    github_client_secret: str | None = None
    google_client_id: str | None = None
    google_client_secret: str | None = None
    # Mail for the sign-in links. Without smtp_host the e-mail way is not offered.
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_starttls: bool = True
    mail_from: str = MAIL_FROM
    # Premium agents. Without an OpenRouter key they answer with a local fake model that costs nothing.
    agents_enabled: bool = True  # the kill switch: false refuses every agent request at once
    agents_disabled: tuple[str, ...] = ()  # single agents switched off by id
    agents_monthly_budget_usd: float = 20.0  # all learners together; past it every agent request is refused
    openrouter_api_key: str | None = None
    agent_model: str = "openai/gpt-4o-mini"
    agent_price_in: float = 0.15  # USD per million input tokens of agent_model; check OpenRouter before going live
    agent_price_out: float = 0.60  # USD per million output tokens
    # Stripe (test mode first). The premium plan is sold only when all three are set.
    stripe_api_key: str | None = None
    stripe_webhook_key: str | None = None
    stripe_price_id: str | None = None
    # Who may read the governance report (/admin/governance).
    admin_emails: tuple[str, ...] = ()

    @property
    def agents_live(self) -> bool:
        """True only with a key: the agents then call OpenRouter and spend money."""
        return bool(self.openrouter_api_key)

    @property
    def billing(self) -> bool:
        return bool(self.stripe_api_key and self.stripe_webhook_key and self.stripe_price_id)

    @property
    def cookie_secure(self) -> bool:
        return self.api_url.startswith("https://")

    @classmethod
    def from_env(cls) -> Settings:
        raw = _env("CONTENT_DIR")
        content_dir = Path(raw) if raw else _find_content_dir(Path(__file__).resolve().parent)
        return cls(
            content_dir=content_dir,
            database_url=_env("DATABASE_URL"),
            web_url=(_env("WEB_URL") or WEB_URL).rstrip("/"),
            api_url=(_env("API_URL") or API_URL).rstrip("/"),
            github_client_id=_env("GITHUB_CLIENT_ID"),
            github_client_secret=_env("GITHUB_CLIENT_SECRET"),
            google_client_id=_env("GOOGLE_CLIENT_ID"),
            google_client_secret=_env("GOOGLE_CLIENT_SECRET"),
            smtp_host=_env("SMTP_HOST"),
            smtp_port=int(_env("SMTP_PORT") or 587),
            smtp_user=_env("SMTP_USER"),
            smtp_password=_env("SMTP_PASSWORD"),
            smtp_starttls=(_env("SMTP_STARTTLS") or "true").lower() != "false",
            mail_from=_env("MAIL_FROM") or MAIL_FROM,
            agents_enabled=(_env("AGENTS_ENABLED") or "true").lower() != "false",
            agents_disabled=_list(_env("AGENTS_DISABLED")),
            agents_monthly_budget_usd=float(_env("AGENTS_MONTHLY_BUDGET_USD") or 20.0),
            openrouter_api_key=_env("OPENROUTER_API_KEY"),
            agent_model=_env("AGENT_MODEL") or "openai/gpt-4o-mini",
            agent_price_in=float(_env("AGENT_PRICE_IN") or 0.15),
            agent_price_out=float(_env("AGENT_PRICE_OUT") or 0.60),
            stripe_api_key=_env("STRIPE_API_KEY"),
            stripe_webhook_key=_env("STRIPE_WEBHOOK_KEY"),
            stripe_price_id=_env("STRIPE_PRICE_ID"),
            admin_emails=tuple(e.lower() for e in _list(_env("ADMIN_EMAILS"))),
        )


@lru_cache
def get_settings() -> Settings:
    return Settings.from_env()
