"""The prebuilt Management Overview: spec file, compiler support and the seed (REQ-029)."""

from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from uuid import UUID

import pytest
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from aiad.dashboards import service
from aiad.dashboards.prebuilt import (
    load_capacity_delivery,
    load_management_overview,
    seed_capacity_delivery,
    seed_management_overview,
)
from aiad.dashboards.spec import WidgetQuery
from aiad.metrics.compiler import DEFERRED, CompileError, GlobalFilters, compile_query
from aiad.tenancy.context import TenantContext, tenant_session
from db.conftest import migrated_url, owner_url  # noqa: F401
from metrics.test_curated_delivery import (  # noqa: F401
    OTHER,
    _as_role,
    _refresh,
    owner,
    seeded,
    worker,
)
from metrics.test_curated_delivery import T as SEEDED

pytestmark = pytest.mark.req("REQ-029")
T = "prebuilt-test"
T2 = "prebuilt-test-2"


def test_req029_every_widget_compiles_and_none_shows_a_deferred_metric() -> None:
    title, widgets = load_management_overview()
    assert title == "Management Overview"
    metrics = {w.query.metric for w in widgets}
    assert metrics == {"hours", "billable_ratio", "pipeline", "delivery_health"}
    assert metrics.isdisjoint(DEFERRED)
    for w in widgets:
        assert compile_query(w.query, T).sql


@pytest.mark.req("REQ-031")
def test_req031_capacity_delivery_compiles_has_no_deferred_metric_and_rows_sum_to_twelve() -> None:
    title, widgets = load_capacity_delivery()
    assert title == "Capacity and Delivery"
    assert {w.query.metric for w in widgets} == {"hours", "billable_ratio", "delivery_health"}
    assert not {w.query.metric for w in widgets} & DEFERRED
    for w in widgets:
        assert compile_query(w.query, T).sql
    # Delivery health is the full-width last row, so a hidden widget leaves no gap.
    assert (widgets[-1].query.metric, widgets[-1].layout.w) == ("delivery_health", 12)
    assert widgets[-1].query.dimensions == ["project"]
    rows: list[int] = [0]
    used = 0
    for w in widgets:
        if used + w.layout.w > 12:
            rows.append(0)
            used = 0
        rows[-1] += w.layout.w
        used += w.layout.w
    assert rows == [12, 12, 12, 12]


def test_req029_layout_follows_template_a_rows_that_each_sum_to_twelve() -> None:
    _, widgets = load_management_overview()
    assert [(w.title, w.type, w.layout.w) for w in widgets] == [
        ("Hours", "kpi", 4),
        ("Billable ratio", "kpi", 4),
        ("Deals, all stages", "kpi", 4),
        ("Billable ratio per team", "bar", 4),
        ("Hours per team", "bar", 8),
        ("Hours per person", "bar", 6),
        ("Billable ratio per person", "bar", 6),
        ("Delivery health", "table", 12),
    ]
    rows: list[int] = []
    used = 12
    for w in widgets:
        if used + w.layout.w > 12:
            rows.append(0)
            used = 0
        rows[-1] += w.layout.w
        used += w.layout.w
    assert rows == [12, 12, 12, 12]


def test_req029_snapshot_metrics_have_their_own_view_and_flag_global_filters() -> None:
    query = WidgetQuery(metric="delivery_health")
    compiled = compile_query(query, T, GlobalFilters())
    assert "curated.v_delivery_health" in compiled.sql
    assert compiled.notes == []
    assert "curated.v_pipeline" in compile_query(WidgetQuery(metric="pipeline"), T).sql
    flagged = compile_query(query, T, GlobalFilters(date(2026, 1, 1), None, (UUID(int=1),)))
    assert flagged.notes == ["filter_not_applicable:date", "filter_not_applicable:client"]


@pytest.mark.req("REQ-031")
def test_req031_delivery_health_groups_by_project_and_only_by_project() -> None:
    compiled = compile_query(WidgetQuery(metric="delivery_health", dimensions=["project"]), T)
    assert "project_id" in compiled.sql
    assert "GROUP BY project_id" in compiled.sql
    assert "WHERE tenant_id = :tenant_id" in compiled.sql
    assert compiled.params == {"tenant_id": T}
    assert [c["name"] for c in compiled.columns] == [
        "project",
        "overdue_share",
        "sprint_completion",
        "open_bugs",
    ]
    for bad in (["person"], ["project", "team"]):
        with pytest.raises(CompileError):
            compile_query(WidgetQuery(metric="delivery_health", dimensions=bad), T)
    with pytest.raises(CompileError):
        compile_query(WidgetQuery(metric="pipeline", dimensions=["project"]), T)


@pytest.mark.parametrize(
    "fields",
    [
        {"dimensions": ["person"]},
        {"filters": {"client": "x"}},
        {"time_range": "2026-01"},
        {"compare_to": "2026-01"},
    ],
)
def test_req029_snapshot_metrics_reject_dimensions_filters_periods_and_compare_to(
    fields: dict[str, object],
) -> None:
    with pytest.raises(CompileError):
        compile_query(WidgetQuery.model_validate({"metric": "pipeline", **fields}), T)


def test_req029_snapshot_metrics_reject_a_reversed_date_range() -> None:
    reversed_range = GlobalFilters(date(2026, 3, 1), date(2026, 1, 1))
    with pytest.raises(CompileError, match="dateFrom"):
        compile_query(WidgetQuery(metric="pipeline"), T, reversed_range)


@pytest.mark.integration
async def test_req029_snapshot_sql_runs_as_aiad_app_with_the_numbers_of_its_own_tenant(
    seeded: Engine,  # noqa: F811
    worker: AsyncEngine,  # noqa: F811
) -> None:
    await _refresh(worker)
    with seeded.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO core.deal (tenant_id, source, source_id, name, pipeline, stage,"
                " status, amount) VALUES (:o, 'hubspot', 'o1', 'Other Deal', 'sales', 'x',"
                " 'open', 1)"
            ),
            {"o": OTHER},
        )

    def run(metric: str, compile_for: str, session_tenant: str) -> dict[str, object]:
        compiled = compile_query(WidgetQuery(metric=metric), compile_for)
        with seeded.begin() as conn:
            _as_role(conn, "aiad_app", session_tenant, "management")
            return dict(conn.execute(text(compiled.sql), compiled.params).mappings().one())

    assert run("pipeline", SEEDED, SEEDED) == {"deals": 4}
    # Hand figures of test_curated_delivery: 2 of 3 open issues overdue, 1 of 3 resolved.
    assert run("delivery_health", SEEDED, SEEDED) == {
        "overdue_share": Decimal("0.6667"),
        "sprint_completion": Decimal("0.3333"),
        "open_bugs": 2,
    }
    assert run("pipeline", OTHER, OTHER) == {"deals": 1}
    # The query of one tenant in the session of the other: RLS hides every row.
    assert run("pipeline", SEEDED, OTHER) == {"deals": 0}
    assert run("delivery_health", SEEDED, OTHER) == {
        "overdue_share": None,
        "sprint_completion": None,
        "open_bugs": 0,
    }


@pytest.fixture
def tenant(migrated_url: str) -> Iterator[str]:  # noqa: F811
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        for t in (T, T2):
            conn.execute(
                text(
                    "INSERT INTO app.tenant (tenant_id, display_name, status, is_eval)"
                    " VALUES (:t, :t, 'live', true) ON CONFLICT DO NOTHING"
                ),
                {"t": t},
            )
        for t, oid, roles in (
            (T, "m1", "{management}"),
            (T, "a1", "{admin}"),
            (T, "m2", "{management}"),
            (T2, "m3", "{management}"),
        ):
            conn.execute(
                text(
                    "INSERT INTO app.user_account (tenant_id, entra_object_id, display_name,"
                    " email, roles) VALUES (:t, :o, :o, 'x@example.invalid', CAST(:r AS text[]))"
                ),
                {"t": t, "o": oid, "r": roles},
            )
    yield T
    with engine.begin() as conn:
        for t in (T, T2):
            conn.execute(text("DELETE FROM app.dashboard WHERE tenant_id = :t"), {"t": t})
            conn.execute(text("DELETE FROM app.user_account WHERE tenant_id = :t"), {"t": t})
            conn.execute(text("DELETE FROM app.tenant WHERE tenant_id = :t"), {"t": t})
    engine.dispose()


async def _user(engine: AsyncEngine, oid: str) -> UUID:
    async with engine.connect() as conn:
        found = await conn.scalar(
            text("SELECT user_id FROM app.user_account WHERE entra_object_id = :o"), {"o": oid}
        )
    assert isinstance(found, UUID)
    return found


@pytest.mark.integration
async def test_req029_seed_shares_with_management_only_and_is_repeatable(
    owner_url: str,  # noqa: F811
    tenant: str,
) -> None:
    url = make_url(owner_url).set(drivername="postgresql+psycopg")
    engine = create_async_engine(url.render_as_string(hide_password=False))
    try:
        assert await seed_management_overview(engine, tenant) == 2
        assert await seed_management_overview(engine, tenant) == 2
        with pytest.raises(LookupError):
            await seed_management_overview(engine, "no-such-tenant")
        viewer = await _user(engine, "m1")
        # A copy with the same title, shared by another user, is not the prebuilt one.
        async with engine.begin() as conn:
            copy = await conn.scalar(
                text(
                    "INSERT INTO app.dashboard (tenant_id, owner_id, title)"
                    " SELECT :t, user_id, 'Management Overview' FROM app.user_account"
                    " WHERE tenant_id = :t AND entra_object_id = 'm2' RETURNING id"
                ),
                {"t": tenant},
            )
            await conn.execute(
                text(
                    "INSERT INTO app.dashboard_share (tenant_id, dashboard_id, owner_id, user_id)"
                    " SELECT :t, :d, owner_id, :u FROM app.dashboard WHERE id = :d"
                ),
                {"t": tenant, "d": copy, "u": viewer},
            )
        context = TenantContext(tenant, "test", ("management",))
        async with tenant_session(engine, context) as session:
            listing = await service.list_dashboards(session, service.Caller(tenant, str(viewer)))
    finally:
        await engine.dispose()
    assert sorted((d["kind"], d["prebuilt"]) for d in listing) == [
        ("shared", False),
        ("shared", True),
    ]
    sync = create_engine(owner_url)
    with sync.connect() as conn:
        counts = {
            (name, t): conn.execute(
                text(f"SELECT count(*) FROM app.{name} WHERE tenant_id = :t"),  # noqa: S608
                {"t": t},
            ).scalar_one()
            for name in ("dashboard", "widget", "dashboard_share")
            for t in (tenant, T2)
        }
        sharers = {
            r[0]
            for r in conn.execute(
                text(
                    "SELECT u.entra_object_id FROM app.dashboard_share s JOIN app.user_account u"
                    " ON u.user_id = s.user_id WHERE s.tenant_id = :t AND s.dashboard_id <> :c"
                ),
                {"t": tenant, "c": copy},
            )
        }
        system_roles = conn.execute(
            text(
                "SELECT roles FROM app.user_account"
                " WHERE tenant_id = :t AND entra_object_id = 'system:prebuilt-dashboards'"
            ),
            {"t": tenant},
        ).scalar_one()
    sync.dispose()
    assert counts[("dashboard", tenant)] == 2  # the prebuilt one and the copy
    assert counts[("widget", tenant)] == len(load_management_overview()[1])
    assert counts[("dashboard_share", tenant)] == 3  # m1 and m2, plus the copy shared with m1
    assert sharers == {"m1", "m2"}  # the admin-only user gets no share
    assert system_roles == []
    assert [counts[(n, T2)] for n in ("dashboard", "widget", "dashboard_share")] == [0, 0, 0]


@pytest.mark.integration
@pytest.mark.req("REQ-031")
async def test_req031_seed_adds_capacity_delivery_next_to_the_overview_and_is_repeatable(
    owner_url: str,  # noqa: F811
    tenant: str,
) -> None:
    url = make_url(owner_url).set(drivername="postgresql+psycopg")
    engine = create_async_engine(url.render_as_string(hide_password=False))
    try:
        await seed_management_overview(engine, tenant)
        assert await seed_capacity_delivery(engine, tenant) == 2
        assert await seed_capacity_delivery(engine, tenant) == 2
        # Two seeds of the dashboard must leave one copy shared with the Management users only.
        async with engine.connect() as conn:
            sharers = {
                r[0]
                for r in await conn.execute(
                    text(
                        "SELECT u.entra_object_id FROM app.dashboard_share s"
                        " JOIN app.dashboard d ON d.id = s.dashboard_id"
                        " JOIN app.user_account u ON u.user_id = s.user_id"
                        " WHERE s.tenant_id = :t AND d.title = 'Capacity and Delivery'"
                    ),
                    {"t": tenant},
                )
            }
        assert sharers == {"m1", "m2"}
        viewer = await _user(engine, "m1")
        context = TenantContext(tenant, "test", ("management",))
        async with tenant_session(engine, context) as session:
            listing = await service.list_dashboards(session, service.Caller(tenant, str(viewer)))
    finally:
        await engine.dispose()
    assert sorted((d["title"], d["prebuilt"]) for d in listing) == [
        ("Capacity and Delivery", True),
        ("Management Overview", True),
    ]


class _Settings:
    def owner_database_url(self) -> str:
        return "postgresql+psycopg://unused"


def _fake_cli(monkeypatch: pytest.MonkeyPatch, viewers: int | Exception) -> list[str]:
    from aiad import cli

    disposed: list[str] = []

    class _Engine:
        async def dispose(self) -> None:
            disposed.append("disposed")

    async def fake_seed(engine: object, tenant: str) -> int:
        if isinstance(viewers, Exception):
            raise viewers
        return viewers

    monkeypatch.setattr(cli, "get_settings", lambda: _Settings())
    monkeypatch.setattr(cli, "create_async_engine", lambda _url: _Engine())
    monkeypatch.setattr(cli, "seed_management_overview", fake_seed)
    monkeypatch.setattr(cli, "seed_capacity_delivery", fake_seed)
    return disposed


def test_req029_cli_seeds_and_reports_the_viewers(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from aiad.cli import main

    disposed = _fake_cli(monkeypatch, 3)
    assert main(["seed-dashboards", "eval"]) == 0
    out = capsys.readouterr().out
    assert "eval: Management Overview shared with 3 users" in out
    assert "eval: Capacity and Delivery shared with 3 users" in out
    assert disposed == ["disposed"]


def test_req029_cli_reports_an_unknown_tenant_and_an_empty_name(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from aiad.cli import main

    _fake_cli(monkeypatch, LookupError("unknown tenant: nope"))
    assert main(["seed-dashboards", "nope"]) == 1
    assert "unknown tenant: nope" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        main(["seed-dashboards", " "])
