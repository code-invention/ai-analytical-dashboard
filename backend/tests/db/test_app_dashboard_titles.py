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
