"""Curated revenue, forecast, margin and unbilled hours with fixed synthetic numbers.

Project P1 invoices in January: 1000 (sent) + 500 (paid); a February draft of 9999 does not
count. P2 has a 300 invoice without a client (the project's client applies). Rates: A costs
50 per hour in January and 60 from February; B costs 30.
"""

from collections.abc import AsyncIterator, Iterator
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import Connection, Engine, create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from aiad.metrics.refresh import refresh_hours, refresh_invoices
from aiad.tenancy.worker import run_job
from db.conftest import migrated_url, owner_url  # noqa: F401
from sync.conftest import role_url

pytestmark = pytest.mark.integration

T, OTHER = "futurebrains", "ew-tec"
A, B, CLIENT, P1, P2, P3 = (f"00000000-0000-0000-0000-{n:012d}" for n in range(1, 7))
AS_OF = date(2026, 2, 28)

_SEED = """
INSERT INTO core.client (id, tenant_id, source, source_id, name)
  VALUES ('{CLIENT}', :t, 'moco', 'c1', 'Synthetic Client');
INSERT INTO core.project (id, tenant_id, source, source_id, client_id, name) VALUES
  ('{P1}', :t, 'moco', 'p1', '{CLIENT}', 'Synthetic P1'),
  ('{P2}', :t, 'moco', 'p2', '{CLIENT}', 'Synthetic P2'),
  ('{P3}', :t, 'moco', 'p3', '{CLIENT}', 'Synthetic P3');
INSERT INTO core.person (id, tenant_id, name) VALUES
  ('{A}', :t, 'Person A'), ('{B}', :t, 'Person B');
INSERT INTO core.invoice
  (tenant_id, source, source_id, client_id, project_id, invoice_date, status, net_amount) VALUES
  (:t, 'moco', 'i1', '{CLIENT}', '{P1}', '2026-01-15', 'sent', 1000),
  (:t, 'moco', 'i2', '{CLIENT}', '{P1}', '2026-01-20', 'paid', 500),
  (:t, 'moco', 'i3', '{CLIENT}', '{P1}', '2026-02-10', 'draft', 9999),
  (:t, 'moco', 'i4', NULL, '{P2}', '2026-01-10', 'created', 300);
INSERT INTO core.planned_billing (tenant_id, source, source_id, project_id, period_month, amount)
  VALUES (:t, 'moco', 'b1', '{P1}', '2026-03-01', 2000),
  (:t, 'moco', 'b2', '{P2}', '2026-03-01', 700);
INSERT INTO core.internal_cost_rate (tenant_id, person_id, valid_from, valid_to, hourly_cost)
  VALUES (:t, '{A}', '2026-01-01', '2026-01-31', 50), (:t, '{A}', '2026-02-01', NULL, 60),
  (:t, '{B}', '2026-01-01', NULL, 30);
INSERT INTO core.time_entry
  (tenant_id, source, source_id, person_id, project_id, entry_date, hours, billable) VALUES
  (:t, 'moco', 't1', '{A}', '{P1}', '2026-01-05', 8, true),
  (:t, 'moco', 't2', '{A}', '{P1}', '2026-01-06', 4, true),
  (:t, 'moco', 't3', '{A}', '{P2}', '2026-01-06', 2, false),
  (:t, 'moco', 't4', '{B}', '{P1}', '2026-01-05', 4, true),
  (:t, 'moco', 't5', '{B}', '{P2}', '2026-01-07', 2, false),
  (:t, 'moco', 't6', '{A}', '{P1}', '2026-02-02', 10, true),
  (:t, 'moco', 't7', '{A}', '{P3}', '2026-01-08', 6, true);
"""
# Another tenant with one invoice: its rows must stay out of the refreshed tenant.
_SEED_OTHER = """
INSERT INTO core.project (id, tenant_id, source, source_id, name)
  VALUES ('00000000-0000-0000-0000-000000000012', :o, 'moco', 'p1', 'Other Project');
INSERT INTO core.invoice (tenant_id, source, source_id, project_id, invoice_date, net_amount)
  VALUES (:o, 'moco', 'i1', '00000000-0000-0000-0000-000000000012', '2026-01-05', 77);
"""
_IDS = {"A": A, "B": B, "CLIENT": CLIENT, "P1": P1, "P2": P2, "P3": P3}
_CLEAN = (
    "curated.agg_invoice_monthly",
    "curated.agg_hours_daily",
    "curated.agg_capacity_daily",
    "core.time_entry",
    "core.internal_cost_rate",
    "core.planned_billing",
    "core.invoice",
    "core.person",
    "core.project",
    "core.client",
)
_VIEWS = ("v_revenue", "v_revenue_forecast", "v_project_margin", "v_unbilled_hours")


def _fill(sql: str) -> list[str]:
    return [s for s in sql.format(**_IDS).split(";") if s.strip()]


@pytest.fixture
def owner(migrated_url: str) -> Iterator[Engine]:  # noqa: F811
    """Superuser engine with the seeded data committed; removed afterwards."""
    engine = create_engine(migrated_url)

    def clean() -> None:
        with engine.begin() as conn:
            for table in _CLEAN:
                conn.execute(text(f"DELETE FROM {table}"))  # noqa: S608

    clean()
    with engine.begin() as conn:
        for statement in _fill(_SEED):
            conn.execute(text(statement), {"t": T})
        for statement in _fill(_SEED_OTHER):
            conn.execute(text(statement), {"o": OTHER})
    yield engine
    clean()
    engine.dispose()


@pytest.fixture
async def worker(migrated_url: str) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    engine = create_async_engine(role_url(migrated_url, "aiad_worker"), pool_size=2)
    yield engine
    await engine.dispose()


async def _refresh(worker: AsyncEngine, tenant: str = T) -> None:
    async def both(session: AsyncSession) -> None:
        await refresh_hours(session, AS_OF)
        await refresh_invoices(session)

    await run_job(worker, tenant, both)


def _as_role(conn: Connection, role: str, tenant: str, roles: str) -> None:
    conn.execute(
        text("SELECT set_config('app.tenant_id', :t, true), set_config('app.roles', :r, true)"),
        {"t": tenant, "r": roles},
    )
    conn.execute(text(f"SET LOCAL ROLE {role}"))


def _rows(conn: Connection, view: str, key: str, **where: str) -> dict[str, dict[str, Any]]:
    """Rows of a view as Management of tenant T, keyed by `key`."""
    _as_role(conn, "aiad_app", T, "management")
    clause = "".join(f" AND {c} = :{c}" for c in where)
    rows = conn.execute(
        text(f"SELECT {key}::text AS k, * FROM curated.{view} WHERE tenant_id = :t{clause}"),  # noqa: S608
        {"t": T, **where},
    ).mappings()
    return {r["k"]: dict(r) for r in rows}


@pytest.mark.req("REQ-019")
async def test_req019_revenue_sums_invoiced_net_amount_without_drafts(
    owner: Engine, worker: AsyncEngine
) -> None:
    await _refresh(worker)

    with owner.connect() as conn:
        project = _rows(
            conn, "v_revenue", "dimension_id", dimension="project", period_month="2026-01-01"
        )
    with owner.connect() as conn:
        client = _rows(
            conn, "v_revenue", "dimension_id", dimension="client", period_month="2026-01-01"
        )
    with owner.connect() as conn:
        february = _rows(
            conn, "v_revenue", "dimension_id", dimension="project", period_month="2026-02-01"
        )
    assert project[P1]["revenue"] == Decimal(1500)
    assert project[P2]["revenue"] == Decimal(300)
    assert client[CLIENT]["revenue"] == Decimal(1800)  # P2's invoice takes the project's client
    assert february == {}  # the only February invoice is a draft


@pytest.mark.req("REQ-019")
async def test_req019_forecast_sums_planned_billing_per_month_and_client(
    owner: Engine, worker: AsyncEngine
) -> None:
    with owner.connect() as conn:
        project = _rows(conn, "v_revenue_forecast", "dimension_id", dimension="project")
    with owner.connect() as conn:
        client = _rows(conn, "v_revenue_forecast", "dimension_id", dimension="client")
    assert project[P1]["forecast_revenue"] == Decimal(2000)
    assert project[P2]["forecast_revenue"] == Decimal(700)
    assert client[CLIENT]["forecast_revenue"] == Decimal(2700)
    assert client[CLIENT]["period_month"] == date(2026, 3, 1)


@pytest.mark.req("REQ-019")
@pytest.mark.req("REQ-053")
async def test_req053_margin_uses_the_internal_cost_rate_valid_on_the_day(
    owner: Engine, worker: AsyncEngine
) -> None:
    await _refresh(worker)

    with owner.connect() as conn:
        january = _rows(conn, "v_project_margin", "project_id", period_month="2026-01-01")
    with owner.connect() as conn:
        february = _rows(conn, "v_project_margin", "project_id", period_month="2026-02-01")
    assert january[P1]["cost"] == Decimal(720)  # A 12 h x 50 + B 4 h x 30
    assert january[P1]["margin_amount"] == Decimal(780)
    assert january[P1]["margin"] == Decimal("0.5200")  # 780 / 1500
    assert january[P2]["margin"] == Decimal("0.4667")  # (300 - 100 - 60) / 300
    assert february[P1]["cost"] == Decimal(600)  # A 10 h x 60 after the rate change
    assert february[P1]["margin"] is None  # no revenue: no ratio instead of a division error


@pytest.mark.req("REQ-019")
async def test_req019_unbilled_hours_are_billable_hours_after_the_last_invoice(
    owner: Engine, worker: AsyncEngine
) -> None:
    await _refresh(worker)

    with owner.connect() as conn:
        project = _rows(
            conn, "v_unbilled_hours", "dimension_id || period_month::text", dimension="project"
        )
    with owner.connect() as conn:
        client = _rows(conn, "v_unbilled_hours", "period_month::text", dimension="client")
    # P1: January hours precede the 20 Jan invoice; 10 h on 2 Feb are unbilled.
    assert project[f"{P1}2026-02-01"]["unbilled_hours"] == 10
    assert f"{P1}2026-01-01" not in project
    assert project[f"{P3}2026-01-01"]["unbilled_hours"] == 6  # never invoiced
    assert f"{P2}2026-01-01" not in project  # only non-billable hours
    assert client["2026-01-01"]["unbilled_hours"] == 6
    assert client["2026-02-01"]["unbilled_hours"] == 10


@pytest.mark.req("REQ-019")
async def test_req019_refresh_is_idempotent_and_stays_in_the_job_tenant(
    owner: Engine, worker: AsyncEngine
) -> None:
    await _refresh(worker)
    await _refresh(worker)

    with owner.connect() as conn:
        counts = [
            conn.execute(
                text("SELECT count(*) FROM curated.agg_invoice_monthly WHERE tenant_id = :t"),
                {"t": t},
            ).scalar_one()
            for t in (T, OTHER)
        ]
    assert counts == [2, 0]  # P1 and P2 in January; the draft and the other tenant add none


@pytest.mark.req("REQ-053")
@pytest.mark.parametrize("roles", ["", "admin", "management-ish"])
@pytest.mark.parametrize("view", _VIEWS)
async def test_req053_users_without_management_get_no_row_from_the_views(
    owner: Engine, worker: AsyncEngine, view: str, roles: str
) -> None:
    await _refresh(worker)

    with owner.connect() as conn:
        _as_role(conn, "aiad_app", T, roles)
        rows = conn.execute(text(f"SELECT count(*) FROM curated.{view}")).scalar_one()  # noqa: S608
    assert rows == 0


@pytest.mark.req("REQ-053")
@pytest.mark.parametrize("role", ["aiad_app", "aiad_ai"])
async def test_req053_management_reads_margin_only_in_its_own_tenant(
    owner: Engine, worker: AsyncEngine, role: str
) -> None:
    await _refresh(worker)
    await _refresh(worker, OTHER)

    with owner.connect() as conn:
        _as_role(conn, role, T, "management")
        own = conn.execute(text("SELECT count(*) FROM curated.v_project_margin")).scalar_one()
    with owner.connect() as conn:
        _as_role(conn, role, OTHER, "management")
        other = conn.execute(text("SELECT count(*) FROM curated.v_revenue")).scalar_one()
    assert own == 4  # P1, P2 and P3 in January, P1 in February
    assert other == 1  # the other tenant's own project invoice only


@pytest.mark.req("REQ-053")
@pytest.mark.parametrize("role", ["aiad_app", "aiad_ai"])
@pytest.mark.parametrize("table", ["core.internal_cost_rate", "curated.agg_invoice_monthly"])
def test_req053_app_and_ai_read_no_cost_rate_and_no_invoice_aggregate_directly(
    owner: Engine, role: str, table: str
) -> None:
    with owner.connect() as conn:
        _as_role(conn, role, T, "management")
        try:
            rows = conn.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()  # noqa: S608
        except DBAPIError as error:
            assert "permission denied" in str(error)
        else:
            assert rows == 0


@pytest.mark.req("REQ-019")
@pytest.mark.parametrize("role", ["aiad_app", "aiad_ai"])
@pytest.mark.parametrize(
    "statement",
    [
        "INSERT INTO curated.agg_invoice_monthly"
        " VALUES ('futurebrains', '2026-01-01', NULL, NULL, 'EUR', 1, 1)",
        "UPDATE curated.agg_invoice_monthly SET net_amount = 0",
        "DELETE FROM curated.agg_invoice_monthly",
        "UPDATE curated.v_revenue SET revenue = 0",
        "DELETE FROM curated.v_project_margin",
        "INSERT INTO curated.v_unbilled_hours (tenant_id) VALUES ('futurebrains')",
        "UPDATE curated.v_revenue_forecast SET forecast_revenue = 0",
    ],
)
def test_req019_app_and_ai_roles_cannot_write_the_revenue_objects(
    owner: Engine, role: str, statement: str
) -> None:
    with owner.connect() as conn:
        _as_role(conn, role, T, "management")
        with pytest.raises(DBAPIError, match="permission denied|not automatically updatable"):
            conn.execute(text(statement))
