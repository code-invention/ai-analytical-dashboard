"""Migration 0071: the title list of `app.ensure_prebuilt_dashboard` and the count (AIAD-535)."""

import pytest
from alembic import command
from sqlalchemy import create_engine, text

from db.conftest import alembic_config, migrated_url, owner_url  # noqa: F401

_ENSURE = "app.ensure_prebuilt_dashboard(text, jsonb)"
_COUNT = "app.prebuilt_dashboard_count()"
_SOURCE = "SELECT prosrc FROM pg_proc WHERE oid = CAST(:f AS regprocedure)"
# Worker and app on the create function, then app and worker on the count function.
_GRANTS = (
    f"SELECT has_function_privilege('aiad_worker', '{_ENSURE}', 'EXECUTE'),"  # noqa: S608
    f" has_function_privilege('aiad_app', '{_ENSURE}', 'EXECUTE'),"
    f" has_function_privilege('aiad_app', '{_COUNT}', 'EXECUTE'),"
    f" has_function_privilege('aiad_worker', '{_COUNT}', 'EXECUTE')"
)
# The chat role and the app role on the two absence views.
_ABSENCE = (
    "SELECT has_table_privilege('aiad_ai', 'curated.v_absence_day', 'SELECT'),"
    " has_table_privilege('aiad_ai', 'curated.v_absence_daily', 'SELECT'),"
    " has_table_privilege('aiad_app', 'curated.v_absence_day', 'SELECT'),"
    " has_table_privilege('aiad_app', 'curated.v_absence_daily', 'SELECT')"
)


@pytest.mark.req("REQ-067")
@pytest.mark.req("REQ-077")
def test_req067_migration_0071_takes_the_absence_views_from_the_chat_role(
    owner_url: str,  # noqa: F811
    migrated_url: str,  # noqa: F811
) -> None:
    config = alembic_config(owner_url)
    engine = create_engine(migrated_url)

    def grants() -> tuple[bool, ...]:
        with engine.connect() as conn:
            return tuple(conn.execute(text(_ABSENCE)).one())

    try:
        assert grants() == (False, False, True, True)
        command.downgrade(config, "0070")
        assert grants() == (True, True, True, True)
        command.upgrade(config, "head")
        assert grants() == (False, False, True, True)
    finally:
        command.upgrade(config, "head")
        engine.dispose()


@pytest.mark.req("REQ-052")
@pytest.mark.req("REQ-094")
def test_req094_migration_0071_adds_the_app_titles_and_its_downgrade_restores_the_old_list(
    owner_url: str,  # noqa: F811
    migrated_url: str,  # noqa: F811
) -> None:
    config = alembic_config(owner_url)
    engine = create_engine(migrated_url)

    def read() -> tuple[str, str, tuple[bool, ...]]:
        with engine.connect() as conn:
            return (
                conn.execute(text(_SOURCE), {"f": _ENSURE}).scalar_one(),
                conn.execute(text(_SOURCE), {"f": _COUNT}).scalar_one(),
                tuple(conn.execute(text(_GRANTS)).one()),
            )

    try:
        ensure, count, grants = read()
        assert "'MOCO', 'Notion', 'Jira', 'HubSpot', 'Asana'" in ensure
        assert "d.title = 'Management Overview'" in count
        # The replace keeps the grants of migration 0041 (REQ-052).
        assert grants == (True, False, True, False)
        command.downgrade(config, "0070")
        ensure, count, grants = read()
        assert "'Management Overview', 'Capacity and Delivery'" in ensure
        assert "'Asana'" not in ensure
        assert "d.title" not in count
        assert grants == (True, False, True, False)
    finally:
        command.upgrade(config, "head")
        engine.dispose()
