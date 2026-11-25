"""The admin_read policy of app.source_budget (migration 0009; PR #89 review finding 3)."""

import pytest
from sqlalchemy import create_engine, text

from isolation.support import role_engine, set_context

pytestmark = pytest.mark.integration

COUNT = text("SELECT tenant_id FROM app.source_budget WHERE source = 'synthetic'")


@pytest.mark.req("REQ-011")
@pytest.mark.parametrize(
    ("roles", "expected"),
    [("employee", []), ("", []), ("admin", ["code-invention"]), ("management", ["code-invention"])],
)
def test_req011_source_budget_rows_are_visible_to_own_tenant_admin_or_management_only(
    migrated_url: str, clean_rows: None, roles: str, expected: list[str]
) -> None:
    owner = create_engine(migrated_url)
    with owner.begin() as conn:
        for tenant in ("code-invention", "ew-tec"):
            conn.execute(
                text(
                    "INSERT INTO app.source_budget"
                    " (tenant_id, source, window_limit, window_seconds)"
                    " VALUES (:t, 'synthetic', 60, 60)"
                ),
                {"t": tenant},
            )
    owner.dispose()
    engine = role_engine(migrated_url, "aiad_app")
    try:
        with engine.begin() as conn:
            set_context(conn, "code-invention", roles)
            seen = [r[0] for r in conn.execute(COUNT)]
    finally:
        engine.dispose()
    assert seen == expected
