"""Runtime settings, read from the environment (never from a committed file)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _find_content_dir(start: Path) -> Path:
    """Walk up from `start` to the monorepo's content/ directory."""
    for parent in (start, *start.parents):
        candidate = parent / "content" / "lessons"
        if candidate.is_dir():
            return parent / "content"
    raise FileNotFoundError("content/ not found; set FREE_ENGLISH_CONTENT_DIR")


@dataclass(frozen=True, slots=True)
class Settings:
    content_dir: Path
    database_url: str | None = None

    @classmethod
    def from_env(cls) -> Settings:
        raw = os.environ.get("FREE_ENGLISH_CONTENT_DIR")
        content_dir = Path(raw) if raw else _find_content_dir(Path(__file__).resolve().parent)
        return cls(content_dir=content_dir, database_url=os.environ.get("FREE_ENGLISH_DATABASE_URL") or None)
