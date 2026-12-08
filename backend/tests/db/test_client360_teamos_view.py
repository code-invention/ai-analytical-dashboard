import pytest
from alembic import command
from sqlalchemy import create_engine, text

from db.conftest import alembic_config, migrated_url, owner_url  # noqa: F401

_GRANTS = (
    "SELECT has_table_privilege('aiad_app', 'curated.v_client_360_teamos', 'SELECT'),"
    " has_table_privilege('aiad_ai', 'curated.v_client_360_teamos', 'SELECT'),"
    " (SELECT viewowner FROM pg_views WHERE schemaname = 'curated'"
    " AND viewname = 'v_client_360_teamos')"
)
_COLUMNS = (
    "SELECT column_name FROM information_schema.columns"
    " WHERE table_schema = 'curated' AND table_name = 'v_client_360_teamos'"
    " ORDER BY ordinal_position"
)


@pytest.mark.req("REQ-030")
def test_req030_migration_0039_downgrade_restores_the_0032_teamos_view(
    owner_url: str,  # noqa: F811
    migrated_url: str,  # noqa: F811
) -> None:
    config = alembic_config(owner_url)
    engine = create_engine(migrated_url)
    try:
        with engine.connect() as conn:
            new = list(conn.execute(text(_COLUMNS)).scalars())
        assert new == [
            "tenant_id", "client_id", "project_id", "project_name", "status", "url",
            "last_edited_at", "start_date", "links", "overview", "success_criteria",
            "business_value", "team",
        ]  # fmt: skip
        with engine.connect() as conn:
            assert tuple(conn.execute(text(_GRANTS)).one()) == (True, True, "aiad_curated_owner")
        command.downgrade(config, "0044")
        with engine.connect() as conn:
            assert list(conn.execute(text(_COLUMNS)).scalars())[-1] == "business_value"
            assert tuple(conn.execute(text(_GRANTS)).one()) == (True, True, "aiad_curated_owner")
        command.upgrade(config, "head")
        command.downgrade(config, "0043")
        with engine.connect() as conn:
            assert list(conn.execute(text(_COLUMNS)).scalars()) == [
                "tenant_id", "client_id", "project_id", "project_name", "status", "url",
                "last_edited_at", "start_date", "links",
            ]  # fmt: skip
            assert tuple(conn.execute(text(_GRANTS)).one()) == (True, True, "aiad_curated_owner")
        command.downgrade(config, "0042")
        with engine.connect() as conn:
            cols = list(conn.execute(text(_COLUMNS)).scalars())
            links = conn.execute(
                text(
                    "SELECT count(*) FROM information_schema.columns WHERE table_schema = 'core'"
                    " AND table_name = 'project' AND column_name = 'links'"
                )
            ).scalar_one()
        assert cols == [
            "tenant_id", "client_id", "project_id", "project_name", "status", "url",
            "last_edited_at",
        ] and links == 0  # fmt: skip
        command.downgrade(config, "0038")
        with engine.connect() as conn:
            assert tuple(conn.execute(text(_GRANTS)).one()) == (True, True, "aiad_curated_owner")
        with engine.connect() as conn:
            old = list(conn.execute(text(_COLUMNS)).scalars())
        assert old == ["tenant_id", "client_id", "title", "url", "last_edited_at"]
        command.upgrade(config, "head")
        with engine.connect() as conn:
            assert tuple(conn.execute(text(_GRANTS)).one()) == (True, True, "aiad_curated_owner")
    finally:
        command.upgrade(config, "head")
        engine.dispose()
