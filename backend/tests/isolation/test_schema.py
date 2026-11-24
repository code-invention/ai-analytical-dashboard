"""Schema checks (REQ-016, REQ-066): tenant_id NOT NULL and forced RLS on every table."""

import pytest
from sqlalchemy import Engine, text

from isolation.support import BUSINESS_SCHEMAS, SCHEMAS, base_tables

pytestmark = pytest.mark.integration

TENANT_SCHEMAS = (*BUSINESS_SCHEMAS, "app")
CANONICAL = (
    "client",
    "project",
    "person",
    "team",
    "time_entry",
    "budget",
    "invoice",
    "planned_billing",
    "deal",
    "issue",
    "sprint",
    "document_chunk",
    "dataset",
)


@pytest.mark.req("REQ-016")
def test_req016_canonical_entities_exist_in_core(owner_engine: Engine) -> None:
    with owner_engine.connect() as conn:
        core = {t.name for t in base_tables(conn) if t.schema == "core"}
    assert sorted(set(CANONICAL) - core) == []


@pytest.mark.req("REQ-016")
def test_req016_every_table_has_a_non_null_tenant_id(owner_engine: Engine) -> None:
    sql = text(
        "SELECT t.table_schema || '.' || t.table_name FROM information_schema.tables t"
        " WHERE t.table_schema = ANY(:s) AND t.table_type = 'BASE TABLE' AND NOT EXISTS ("
        "  SELECT 1 FROM information_schema.columns c WHERE c.table_schema = t.table_schema"
        "  AND c.table_name = t.table_name AND c.column_name = 'tenant_id'"
        "  AND c.is_nullable = 'NO') ORDER BY 1"
    )
    with owner_engine.connect() as conn:
        assert [r[0] for r in conn.execute(sql, {"s": list(TENANT_SCHEMAS)})] == []


@pytest.mark.req("REQ-016")
@pytest.mark.req("REQ-066")
def test_req066_every_table_forces_row_level_security(owner_engine: Engine) -> None:
    sql = text(
        "SELECT n.nspname || '.' || c.relname FROM pg_class c"
        " JOIN pg_namespace n ON n.oid = c.relnamespace"
        " WHERE n.nspname = ANY(:s) AND c.relkind IN ('r', 'p')"
        " AND NOT (c.relrowsecurity AND c.relforcerowsecurity) ORDER BY 1"
    )
    with owner_engine.connect() as conn:
        assert [r[0] for r in conn.execute(sql, {"s": list(SCHEMAS)})] == []
