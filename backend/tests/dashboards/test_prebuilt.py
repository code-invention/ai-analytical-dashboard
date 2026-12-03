"""The prebuilt Management Overview: spec file, compiler support and the seed (REQ-029)."""

from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from aiad.dashboards.prebuilt import load_management_overview, seed_management_overview
from aiad.dashboards.spec import WidgetQuery
from aiad.metrics.compiler import DEFERRED, CompileError, GlobalFilters, compile_query
from db.conftest import migrated_url, owner_url  # noqa: F401

pytestmark = pytest.mark.req("REQ-029")
T = "prebuilt-test"


def test_req029_every_widget_compiles_and_none_shows_a_deferred_metric() -> None:
    title, widgets = load_management_overview()
    assert title == "Management Overview"
    metrics = {w.query.metric for w in widgets}
    assert metrics == {"hours", "billable_ratio", "pipeline", "delivery_health"}
    assert metrics.isdisjoint(DEFERRED)
    for w in widgets:
        assert compile_query(w.query, T).sql


def test_req029_snapshot_metrics_have_their_own_view_and_flag_global_filters() -> None:
    query = WidgetQuery(metric="delivery_health")
    compiled = compile_query(query, T, GlobalFilters(date_from=None, date_to=None))
    assert "curated.v_delivery_health" in compiled.sql
    assert compiled.notes == []
    pipeline = compile_query(WidgetQuery(metric="pipeline"), T, GlobalFilters(client_ids=()))
    assert "curated.v_pipeline" in pipeline.sql
    from datetime import date
    from uuid import UUID

    flagged = compile_query(
        query, T, GlobalFilters(date.fromisoformat("2026-01-01"), None, (UUID(int=1),))
    )
    assert flagged.notes == ["filter_not_applicable:date", "filter_not_applicable:client"]


@pytest.mark.parametrize(
    "fields", [{"dimensions": ["person"]}, {"filters": {"client": "x"}}, {"time_range": "2026-01"}]
)
def test_req029_snapshot_metrics_reject_dimensions_filters_and_periods(
    fields: dict[str, object],
) -> None:
    with pytest.raises(CompileError):
        compile_query(WidgetQuery.model_validate({"metric": "pipeline", **fields}), T)


@pytest.fixture
def tenant(migrated_url: str) -> Iterator[str]:  # noqa: F811
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.tenant (tenant_id, display_name, status, is_eval)"
                " VALUES (:t, :t, 'live', true) ON CONFLICT DO NOTHING"
            ),
            {"t": T},
        )
        for oid, roles in (("m1", "{management}"), ("a1", "{admin}"), ("m2", "{management}")):
            conn.execute(
                text(
                    "INSERT INTO app.user_account (tenant_id, entra_object_id, display_name,"
                    " email, roles) VALUES (:t, :o, :o, 'x@example.invalid', CAST(:r AS text[]))"
                ),
                {"t": T, "o": oid, "r": roles},
            )
    yield T
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM app.dashboard WHERE tenant_id = :t"), {"t": T})
        conn.execute(text("DELETE FROM app.user_account WHERE tenant_id = :t"), {"t": T})
        conn.execute(text("DELETE FROM app.tenant WHERE tenant_id = :t"), {"t": T})
    engine.dispose()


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
    finally:
        await engine.dispose()
    sync = create_engine(owner_url)
    with sync.connect() as conn:
        dashboards = conn.execute(
            text("SELECT count(*) FROM app.dashboard WHERE tenant_id = :t"), {"t": tenant}
        ).scalar_one()
        widgets = conn.execute(
            text("SELECT count(*) FROM app.widget WHERE tenant_id = :t"), {"t": tenant}
        ).scalar_one()
    sync.dispose()
    assert dashboards == 1
    assert widgets == len(load_management_overview()[1])
