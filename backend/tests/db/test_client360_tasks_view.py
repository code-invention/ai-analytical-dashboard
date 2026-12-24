"""Migrations 0072 and 0073: what the downgrades restore (reviews of PR #459 and PR #460)."""

import pytest
from alembic import command
from sqlalchemy import create_engine, text

from db.conftest import alembic_config, migrated_url, owner_url  # noqa: F401

_DEAL = "SELECT pg_get_viewdef('curated.v_client_360_deal'::regclass)"
_TASKS = "SELECT to_regclass('curated.v_client_360_tasks') IS NOT NULL"
_PROJECT = "SELECT to_regclass('curated.v_project_360') IS NOT NULL"
_GRANTS = (
    "SELECT has_table_privilege('aiad_app', 'curated.v_client_360_deal', 'SELECT'),"
    " has_table_privilege('aiad_ai', 'curated.v_client_360_deal', 'SELECT')"
)


@pytest.mark.req("REQ-030")
def test_req030_migration_0072_downgrade_restores_the_deal_view_and_drops_the_tasks_view(
    owner_url: str,  # noqa: F811
    migrated_url: str,  # noqa: F811
) -> None:
    config = alembic_config(owner_url)
    engine = create_engine(migrated_url)
    try:
        with engine.connect() as conn:
            assert "stage_label" in conn.execute(text(_DEAL)).scalar_one()
            assert conn.execute(text(_TASKS)).scalar_one() is True
            assert conn.execute(text(_PROJECT)).scalar_one() is True
        command.downgrade(config, "0071")
        with engine.connect() as conn:
            # The 0066 downgrade drops core.deal.stage_label, so the view must not read it here.
            assert "stage_label" not in conn.execute(text(_DEAL)).scalar_one()
            assert conn.execute(text(_TASKS)).scalar_one() is False
            # The way to 0071 runs the 0073 downgrade first: its view is gone too.
            assert conn.execute(text(_PROJECT)).scalar_one() is False
            assert tuple(conn.execute(text(_GRANTS)).one()) == (True, True)
    finally:
        command.upgrade(config, "head")
        engine.dispose()
