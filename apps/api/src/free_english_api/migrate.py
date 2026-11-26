"""Bring the database to the newest schema: `uv run python -m free_english_api.migrate`.

The container runs it before the API starts. `revision "message"` writes a new migration from the models
(against a database already at the newest schema).
"""

from __future__ import annotations

import sys
from pathlib import Path

from alembic import command
from alembic.config import Config

from free_english_api.settings import Settings


def config() -> Config:
    url = Settings.from_env().database_url
    if not url:
        raise SystemExit("FREE_ENGLISH_DATABASE_URL is not set")
    cfg = Config()
    cfg.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
    cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return cfg


def main(argv: list[str]) -> None:
    if argv[:1] == ["revision"]:
        command.revision(config(), message=" ".join(argv[1:]) or "change", autogenerate=True)
    else:
        command.upgrade(config(), "head")


if __name__ == "__main__":
    main(sys.argv[1:])
