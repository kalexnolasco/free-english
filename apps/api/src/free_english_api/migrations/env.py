"""Alembic environment: the database URL comes from FREE_ENGLISH_DATABASE_URL (see migrate.py), never a file."""

from __future__ import annotations

from alembic import context

from free_english_api.db import Base, make_engine

config = context.config


def run() -> None:
    engine = make_engine(config.get_main_option("sqlalchemy.url") or "")
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


run()
