"""Policy checks (REQ-066): a table without a policy, or a FOR ALL policy, fails the suite."""

from typing import Any

import pytest
from sqlalchemy import Engine, text

from isolation.support import BUSINESS_SCHEMAS, SCHEMAS, base_tables

pytestmark = pytest.mark.integration

POLICIES = text(
    "SELECT schemaname, tablename, policyname, cmd, roles::text AS roles,"
    " coalesce(qual, '') || ' ' || coalesce(with_check, '') AS expr"
    " FROM pg_policies WHERE schemaname = ANY(:s) ORDER BY 1, 2, 3"
)


def _policies(engine: Engine) -> list[dict[str, Any]]:
    with engine.connect() as conn:
        rows = conn.execute(POLICIES, {"s": list(SCHEMAS)}).mappings()
        # roles::text renders as {aiad_worker,public}
        return [{**r, "roles": set(r["roles"].strip("{}").split(","))} for r in rows]


def _name(policy: dict[str, Any]) -> str:
    return f"{policy['schemaname']}.{policy['tablename']}.{policy['policyname']}"


@pytest.mark.req("REQ-066")
def test_req066_every_table_has_a_policy(owner_engine: Engine) -> None:
    with owner_engine.connect() as conn:
        tables = {f"{t.schema}.{t.name}" for t in base_tables(conn)}
    covered = {f"{p['schemaname']}.{p['tablename']}" for p in _policies(owner_engine)}
    assert sorted(tables - covered) == []


@pytest.mark.req("REQ-066")
def test_req066_every_policy_filters_by_the_tenant_setting(owner_engine: Engine) -> None:
    unfiltered = [_name(p) for p in _policies(owner_engine) if "app.tenant_id" not in p["expr"]]
    assert unfiltered == []


@pytest.mark.req("REQ-066")
def test_req066_no_worker_policy_uses_for_all(owner_engine: Engine) -> None:
    """Review finding 1 (PR #5): a FOR ALL policy hides a command nobody reviewed."""
    bad = [
        _name(p)
        for p in _policies(owner_engine)
        if p["cmd"] == "ALL" and p["roles"] & {"aiad_worker", "public"}
    ]
    assert bad == []


@pytest.mark.req("REQ-066")
def test_req066_no_app_policy_uses_for_all_on_business_tables(owner_engine: Engine) -> None:
    bad = [
        _name(p)
        for p in _policies(owner_engine)
        if p["cmd"] == "ALL"
        and p["schemaname"] in BUSINESS_SCHEMAS
        and p["roles"] & {"aiad_app", "public"}
    ]
    assert bad == []


@pytest.mark.req("REQ-066")
def test_req066_no_policy_names_the_ai_role_or_public(owner_engine: Engine) -> None:
    """aiad_ai reads curated views as aiad_curated_owner; no table policy names it."""
    bad = [_name(p) for p in _policies(owner_engine) if p["roles"] & {"public", "aiad_ai"}]
    assert bad == []
