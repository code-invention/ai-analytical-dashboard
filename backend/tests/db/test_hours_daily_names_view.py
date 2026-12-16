import pytest
from alembic import command
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from db.conftest import alembic_config, migrated_url, owner_url  # noqa: F401

_COLUMNS = text(
    "SELECT column_name FROM information_schema.columns"
    " WHERE table_schema = 'curated' AND table_name = :view ORDER BY ordinal_position"
)
_GRANTS = text(
    "SELECT has_table_privilege('aiad_app', 'curated.' || :view, 'SELECT'),"
    " has_table_privilege('aiad_ai', 'curated.' || :view, 'SELECT'),"
    " (SELECT viewowner FROM pg_views WHERE schemaname = 'curated' AND viewname = :view)"
)
_OWNED = (True, True, "aiad_curated_owner")
_NAMES = ["person_name", "project_name", "team_names"]
_DRILL = "v_drill_time_entry"
_DAILY = "v_hours_daily"


def _columns(engine: Engine, view: str) -> list[str]:
    with engine.connect() as conn:
        return list(conn.execute(_COLUMNS, {"view": view}).scalars())


def _grants(engine: Engine, view: str) -> tuple[object, ...]:
    with engine.connect() as conn:
        return tuple(conn.execute(_GRANTS, {"view": view}).one())


@pytest.mark.req("REQ-028")
def test_req028_migration_0059_downgrade_rebuilds_the_drill_view_and_the_upgrade_adds_the_names(
    owner_url: str,  # noqa: F811
    migrated_url: str,  # noqa: F811
) -> None:
    config = alembic_config(owner_url)
    engine = create_engine(migrated_url)
    try:
        new = _columns(engine, _DRILL)
        assert new[-3:] == _NAMES
        assert _grants(engine, _DRILL) == _OWNED
        assert _grants(engine, _DAILY) == _OWNED
        command.downgrade(config, "0058")
        # The downgrade drops and rebuilds the view: the old columns, the owner and the grants stay.
        assert _columns(engine, _DRILL) == new[:-3]
        assert _grants(engine, _DRILL) == _OWNED
        assert _columns(engine, _DAILY) == []
        command.upgrade(config, "head")
        assert _columns(engine, _DRILL) == new
        assert _grants(engine, _DRILL) == _OWNED
        assert _grants(engine, _DAILY) == _OWNED
    finally:
        command.upgrade(config, "head")
        engine.dispose()
