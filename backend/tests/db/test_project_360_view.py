"""Migration 0073: the downgrade drops the joined project view (review of PR #460)."""

import pytest
from alembic import command
from sqlalchemy import create_engine, text

from db.conftest import alembic_config, migrated_url, owner_url  # noqa: F401

_VIEW = "SELECT to_regclass('curated.v_project_360') IS NOT NULL"
_GRANTS = (
    "SELECT has_table_privilege('aiad_app', 'curated.v_project_360', 'SELECT'),"
    " has_table_privilege('aiad_ai', 'curated.v_project_360', 'SELECT'),"
    " (SELECT viewowner FROM pg_views WHERE schemaname = 'curated'"
    " AND viewname = 'v_project_360')"
)


@pytest.mark.req("REQ-053")
@pytest.mark.req("REQ-066")
def test_req066_migration_0073_downgrade_drops_the_project_view(
    owner_url: str,  # noqa: F811
    migrated_url: str,  # noqa: F811
) -> None:
    config = alembic_config(owner_url)
    engine = create_engine(migrated_url)
    try:
        with engine.connect() as conn:
            assert conn.execute(text(_VIEW)).scalar_one() is True
        command.downgrade(config, "0072")
        with engine.connect() as conn:
            assert conn.execute(text(_VIEW)).scalar_one() is False
        command.upgrade(config, "head")
        with engine.connect() as conn:
            # The view comes back with its owner and with the read grants of both roles.
            assert tuple(conn.execute(text(_GRANTS)).one()) == (True, True, "aiad_curated_owner")
    finally:
        command.upgrade(config, "head")
        engine.dispose()
