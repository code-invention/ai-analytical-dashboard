"""Alembic environment. Runs as aiad_owner (architecture section 3.3)."""

import os

from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

config = context.config


def _url() -> URL | str:
    # Tests and CI set sqlalchemy.url; the deploy migrate job builds it from the environment.
    configured = config.get_main_option("sqlalchemy.url")
    if configured:
        return configured
    return URL.create(
        "postgresql+psycopg",
        username="aiad_owner",
        password=os.environ["AIAD_OWNER_DB_PASSWORD"],
        host=os.environ.get("DATABASE_HOST", "db"),
        port=int(os.environ.get("DATABASE_PORT", "5432")),
        database=os.environ.get("DATABASE_NAME", "aiad"),
    )


def run_migrations_online() -> None:
    engine = create_engine(_url())
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=None)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


run_migrations_online()
