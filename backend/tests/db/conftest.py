import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, create_engine

BACKEND = Path(__file__).resolve().parents[2]


def alembic_config(url: str | None = None) -> Config:
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "migrations"))
    if url:
        config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return config


@pytest.fixture(scope="module")
def migrated_url() -> Iterator[str]:
    url = os.environ.get("AIAD_TEST_DATABASE_URL")
    if not url:
        pytest.skip("AIAD_TEST_DATABASE_URL is not set")
    command.upgrade(alembic_config(url), "head")
    yield url


@pytest.fixture
def conn(migrated_url: str) -> Iterator[Connection]:
    """A superuser connection in a transaction that is always rolled back."""
    engine = create_engine(migrated_url)
    with engine.connect() as connection:
        yield connection
        connection.rollback()
    engine.dispose()
