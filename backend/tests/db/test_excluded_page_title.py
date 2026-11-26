import pytest
from alembic import command
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

from .conftest import alembic_config

_TITLE_COLUMN = (
    "SELECT 1 FROM information_schema.columns"
    " WHERE table_schema = 'app' AND table_name = 'excluded_page' AND column_name = 'title'"
)


def _has_title(url: str) -> bool:
    engine = create_engine(url)
    with engine.connect() as conn:
        found = conn.execute(text(_TITLE_COLUMN)).first() is not None
    engine.dispose()
    return found


@pytest.mark.req("REQ-077")
def test_req077_excluded_page_has_no_title_column(owner_url: str) -> None:
    assert not _has_title(owner_url)


@pytest.mark.req("REQ-077")
def test_req077_downgrade_restores_the_nullable_checked_title_then_upgrades_again(
    owner_url: str,
) -> None:
    config = alembic_config(owner_url)
    command.downgrade(config, "0016")
    try:
        assert _has_title(owner_url)
        engine = create_engine(owner_url)
        with engine.connect() as conn:
            nullable = conn.execute(
                text(
                    "SELECT is_nullable FROM information_schema.columns WHERE table_schema = 'app'"
                    " AND table_name = 'excluded_page' AND column_name = 'title'"
                )
            ).scalar_one()
            assert nullable == "YES"
            with pytest.raises(IntegrityError, match="excluded_page_title_check"):
                conn.execute(
                    text(
                        "INSERT INTO app.excluded_page (tenant_id, page_id, title)"
                        " VALUES ('code-invention', repeat('a', 32), '')"
                    )
                )
        engine.dispose()
    finally:
        command.upgrade(config, "head")
    assert not _has_title(owner_url)
