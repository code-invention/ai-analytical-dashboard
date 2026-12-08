import pytest
from alembic import command
from sqlalchemy import create_engine, text

from db.conftest import alembic_config, migrated_url, owner_url  # noqa: F401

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
            "last_edited_at",
        ]  # fmt: skip
        command.downgrade(config, "0038")
        with engine.connect() as conn:
            old = list(conn.execute(text(_COLUMNS)).scalars())
        assert old == ["tenant_id", "client_id", "title", "url", "last_edited_at"]
    finally:
        command.upgrade(config, "head")
        engine.dispose()
