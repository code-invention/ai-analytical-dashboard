"""Tenant isolation (REQ-066, REQ-085): every table, every tenant, every database role."""

from collections.abc import Callable

import pytest
from sqlalchemy import Engine, text

from isolation.conftest import purge_tenant, seed_tenant
from isolation.support import (
    CAN_READ,
    NOT_FOR_THE_CHAT,
    Relation,
    base_tables,
    check_tenant,
    relations,
    set_context,
    tenants,
)

pytestmark = pytest.mark.integration

# (database role, SET LOCAL ROLE aiad_ai after the context, app.roles)
# Relations aiad_worker reads across tenants on purpose: it dequeues jobs of every tenant.
WORKER_CROSS_TENANT = frozenset({"app.job"})
ROLE_CASES = [
    pytest.param("aiad_app", False, "management,admin", id="api-user"),
    pytest.param("aiad_app", True, "management", id="ai-tool"),
    pytest.param("aiad_worker", False, "worker", id="worker"),
]


def _expected_own(owner: Engine, tenant: str) -> dict[str, int]:
    """Own row counts from the BYPASSRLS owner; a role must see exactly these."""
    counts: dict[str, int] = {}
    with owner.connect() as conn:
        for table in base_tables(conn):
            if table.has_tenant_id:
                sql = f"SELECT count(*) FROM {table.qualified} WHERE tenant_id = :t"  # noqa: S608
                counts[f"{table.schema}.{table.name}"] = conn.execute(
                    text(sql), {"t": tenant}
                ).scalar_one()
    return counts


def _readable(conn, tables: list[Relation]) -> list[Relation]:  # type: ignore[no-untyped-def]
    return [
        t
        for t in tables
        if conn.execute(text(CAN_READ), {"r": t.qualified, "s": t.schema}).scalar_one()
    ]


@pytest.mark.req("REQ-066")
def test_req066_seed_gives_every_tenant_its_own_rows(
    owner_engine: Engine, seeded: list[str]
) -> None:
    for tenant in seeded:
        own = _expected_own(owner_engine, tenant)
        for table in ("core.client", "core.time_entry", "raw.record", "app.user_account"):
            assert own[table] > 0, f"{tenant} has no rows in {table}"


@pytest.mark.req("REQ-066")
@pytest.mark.parametrize(("role", "ai", "app_roles"), ROLE_CASES)
def test_req066_no_table_returns_a_foreign_row(
    engine_for: Callable[[str], Engine],
    owner_engine: Engine,
    seeded: list[str],
    role: str,
    ai: bool,
    app_roles: str,
) -> None:
    engine = engine_for(role)
    with owner_engine.connect() as conn:
        rels = relations(conn)
        names = tenants(conn)
    assert {"raw", "core", "app"} <= {r.schema for r in rels}
    curated = {r.qualified for r in rels if r.schema == "curated"}
    if ai and not curated:
        pytest.skip("curated has no relations yet; the AI role has nothing to read")
    problems: list[str] = []
    for tenant in names:
        # Exact own-row counts need the full grants of the role; the AI switch narrows them.
        expected = {} if ai else _expected_own(owner_engine, tenant)
        with engine.begin() as conn:
            set_context(conn, tenant, app_roles, ai=ai)
            readable = {r.qualified for r in _readable(conn, rels)}
            # An empty readable set would make the leak check pass without checking anything.
            assert readable, f"{role} reads no relation"
            if ai:
                closed = {r.qualified for r in rels if f"{r.schema}.{r.name}" in NOT_FOR_THE_CHAT}
                assert readable == curated - closed
            cross = WORKER_CROSS_TENANT if role == "aiad_worker" else frozenset()
            problems += check_tenant(conn, tenant, rels, expected, cross)
    assert problems == []


@pytest.mark.req("REQ-066")
@pytest.mark.req("REQ-085")
def test_req085_a_new_tenant_is_included_without_a_code_change(
    engine_for: Callable[[str], Engine], owner_engine: Engine, admin_url: str, seeded: list[str]
) -> None:
    new = "isolation-probe"
    with owner_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.tenant (tenant_id, display_name, status, is_eval)"
                " VALUES (:t, 'Isolation probe', 'onboarding', true)"
            ),
            {"t": new},
        )
    try:
        seed_tenant(admin_url, new)
        with owner_engine.connect() as conn:
            rels, names = relations(conn), tenants(conn)
        assert new in names
        engine = engine_for("aiad_worker")
        problems: list[str] = []
        for tenant in names:
            with engine.begin() as conn:
                set_context(conn, tenant, "worker")
                expected = _expected_own(owner_engine, tenant)
                problems += check_tenant(conn, tenant, rels, expected, WORKER_CROSS_TENANT)
        assert problems == []
    finally:
        purge_tenant(admin_url, new)
        with owner_engine.begin() as conn:
            conn.execute(text("DELETE FROM app.tenant WHERE tenant_id = :t"), {"t": new})


@pytest.mark.req("REQ-066")
@pytest.mark.parametrize(
    ("role", "table", "app_roles"),
    [("aiad_app", "app.user_account", "management"), ("aiad_worker", "core.client", "worker")],
)
def test_req066_pooled_connection_keeps_no_tenant_context(
    engine_for: Callable[[str], Engine], seeded: list[str], role: str, table: str, app_roles: str
) -> None:
    engine = engine_for(role)
    count = f"SELECT count(*) FROM {table}"  # noqa: S608
    with engine.begin() as conn:
        set_context(conn, "code-invention", app_roles)
        assert conn.execute(text(count)).scalar_one() > 0
    # The pool holds one connection, so this transaction reuses it without SET LOCAL.
    with engine.begin() as conn:
        assert not conn.execute(text("SELECT current_setting('app.tenant_id', true)")).scalar_one()
        assert conn.execute(text(count)).scalar_one() == 0


@pytest.mark.req("REQ-066")
def test_req066_rolled_back_transaction_keeps_no_tenant_context(
    engine_for: Callable[[str], Engine], seeded: list[str]
) -> None:
    engine = engine_for("aiad_worker")
    with engine.connect() as conn:
        set_context(conn, "code-invention", "worker")
        conn.rollback()
    with engine.begin() as conn:
        assert conn.execute(text("SELECT count(*) FROM core.client")).scalar_one() == 0


@pytest.mark.req("REQ-066")
@pytest.mark.parametrize("role", ["aiad_app", "aiad_worker"])
def test_req066_without_context_a_role_sees_no_row(
    engine_for: Callable[[str], Engine], seeded: list[str], role: str
) -> None:
    with engine_for(role).begin() as conn:
        readable = _readable(conn, [t for t in base_tables(conn) if t.has_tenant_id])
        assert readable
        for table in readable:
            if role == "aiad_worker" and f"{table.schema}.{table.name}" in WORKER_CROSS_TENANT:
                continue
            sql = f"SELECT count(*) FROM {table.qualified}"  # noqa: S608
            assert conn.execute(text(sql)).scalar_one() == 0, table.qualified
