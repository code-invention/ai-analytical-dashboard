import pytest
from alembic import command
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError, IntegrityError

from .conftest import alembic_config

_INSERT = (
    "INSERT INTO app.audit_event (tenant_id, user_id, step_type, status)"
    " VALUES ('code-invention', 'u-0037', :step, 'ok')"
)
_CLEAN = "DELETE FROM app.audit_event WHERE user_id = 'u-0037'"


@pytest.mark.req("REQ-055")
def test_req055_migration_0037_allows_admin_change_and_downgrade_guards_the_rows(
    owner_url: str, migrated_url: str
) -> None:
    config = alembic_config(owner_url)
    superuser = create_engine(migrated_url)
    try:
        with superuser.begin() as conn:
            conn.execute(text(_INSERT), {"step": "sql"})
            conn.execute(text(_INSERT), {"step": "admin_change"})
            with pytest.raises(IntegrityError):
                with conn.begin_nested():
                    conn.execute(text(_INSERT), {"step": "other"})
        # Rows exist: the downgrade refuses and keeps every row.
        with pytest.raises(DBAPIError, match="holds admin_change rows"):
            command.downgrade(config, "0036")
        with superuser.begin() as conn:
            conn.execute(text("ALTER TABLE app.audit_event DISABLE ROW LEVEL SECURITY"))
            conn.execute(text("DELETE FROM app.audit_event WHERE step_type = 'admin_change'"))
            conn.execute(text("ALTER TABLE app.audit_event ENABLE ROW LEVEL SECURITY"))
        # The AI row stays and the old constraint returns.
        command.downgrade(config, "0036")
        with superuser.begin() as conn:
            kept = conn.execute(
                text("SELECT count(*) FROM app.audit_event WHERE user_id = 'u-0037'")
            ).scalar_one()
            assert kept == 1
            with pytest.raises(IntegrityError):
                with conn.begin_nested():
                    conn.execute(text(_INSERT), {"step": "admin_change"})
    finally:
        command.upgrade(config, "head")
        with superuser.begin() as conn:
            conn.execute(text("ALTER TABLE app.audit_event DISABLE ROW LEVEL SECURITY"))
            conn.execute(text(_CLEAN))
            conn.execute(text("ALTER TABLE app.audit_event ENABLE ROW LEVEL SECURITY"))
        superuser.dispose()
