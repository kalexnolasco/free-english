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
        )


@lru_cache
def get_settings() -> Settings:
    return Settings.from_env()
