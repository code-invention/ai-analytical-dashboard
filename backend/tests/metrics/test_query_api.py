"""Query endpoint on a migrated database: RLS, filters, draft label, ETag (REQ-024 to REQ-071)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date
from typing import Any

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import create_async_engine

from aiad.auth.csrf import CSRF_COOKIE, CSRF_HEADER, issue_token
from aiad.auth.session import SESSION_COOKIE, SessionInfo, hash_session_id
from aiad.config import Settings
from aiad.main import create_app
from aiad.metrics.refresh import refresh_hours
from aiad.tenancy.worker import run_job
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_url
from metrics.test_curated_hours import (
    _CLEAN,
    _SEED,
    _SEED_OTHER,
    AS_OF,
    CLIENT,
    OTHER,
    TEAM,
    B,
    T,
    _fill,
)

pytestmark = pytest.mark.integration

_SECRET = "test-only-session-secret"  # noqa: S105
_TOKEN = issue_token(_SECRET, hash_session_id("synthetic"))
_BODY: dict[str, Any] = {
    "items": [{"widgetId": "w1", "query": {"metric": "hours", "dimensions": ["client"]}}]
}


def _wipe(owner: Any) -> None:
    with owner.begin() as conn:
        conn.execute(text("DELETE FROM app.sync_run"))
        conn.execute(text("DELETE FROM app.job WHERE kind = 'aggregate.refresh'"))
        for table in _CLEAN:
            conn.execute(text(f"DELETE FROM {table}"))  # noqa: S608


@asynccontextmanager
async def http_client(
    url: str, tenant: str = T, roles: tuple[str, ...] = ("management",)
) -> AsyncIterator[httpx.AsyncClient]:
    """A client for the app as `aiad_app`, signed in as a user of `tenant`."""
    engine = create_async_engine(role_url(url, "aiad_app", "AIAD_APP_DB_PASSWORD"))

    async def lookup(_: bytes) -> SessionInfo:
        return SessionInfo(tenant, "u-1", roles)

    settings = Settings(
        aiad_env="dev",
        session_secret=SecretStr(_SECRET),
        entra_redirect_uri="http://test/api/auth/callback",
    )
    app = create_app(settings, engine=engine, session_lookup=lookup)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        cookies={SESSION_COOKIE: "synthetic", CSRF_COOKIE: _TOKEN},
        headers={"Origin": "http://test", CSRF_HEADER: _TOKEN},
    ) as http:
        yield http
    await engine.dispose()


@pytest.fixture
async def query_db(migrated_url: str) -> AsyncIterator[str]:  # noqa: F811
    owner = create_engine(migrated_url)
    _wipe(owner)
    with owner.begin() as conn:
        for statement in _fill(_SEED):
            conn.execute(text(statement), {"t": T})
        for statement in _fill(_SEED_OTHER):
            conn.execute(text(statement), {"o": OTHER})
        conn.execute(
            text(
                "INSERT INTO app.sync_run (tenant_id, source, job_type, ended_at, status)"
                " VALUES (:t, 'moco', 'incremental', '2026-02-01T10:00:00Z', 'success')"
            ),
            {"t": T},
        )
    worker = create_async_engine(role_url(migrated_url, "aiad_worker", "AIAD_WORKER_DB_PASSWORD"))
    for tenant in (T, OTHER):
        await run_job(worker, tenant, lambda s: refresh_hours(s, AS_OF))
    await worker.dispose()
    yield migrated_url
    _wipe(owner)
    owner.dispose()


@pytest.fixture
async def client(query_db: str) -> AsyncIterator[httpx.AsyncClient]:
    async with http_client(query_db) as http:
        yield http


@pytest.mark.req("REQ-024")
async def test_req024_rows_come_from_the_callers_tenant_only(client: httpx.AsyncClient) -> None:
    response = await client.post("/api/query", json=_BODY)

    assert response.status_code == 200
    result = response.json()["results"][0]
    # January 20 h and February 10 h; the other tenant's 5 h stay out
    assert result["rows"] == [["Synthetic Client", 30.0]]
    assert result["rowKeys"] == [CLIENT]  # the row shows the name; the key is the ID
    assert not {"draftDefinition", "metricVersion"} & set(result)  # no approval step
    assert result["freshness"] == [
        {"source": "moco", "lastSuccessAt": "2026-02-01T10:00:00+00:00", "status": "ok"}
    ]


@pytest.mark.req("REQ-036")
async def test_req036_billable_ratio_is_the_billable_share_of_the_booked_hours(
    client: httpx.AsyncClient,
) -> None:
    body = {"items": [{"widgetId": "w", "query": {"metric": "billable_ratio"}}]}

    result = (await client.post("/api/query", json=body)).json()["results"][0]

    assert result["rows"] == [[pytest.approx(26 / 30, abs=1e-4)]]


@pytest.mark.req("REQ-027")
async def test_req027_filters_apply_per_dimension_and_unsupported_ones_are_flagged(
    client: httpx.AsyncClient,
) -> None:
    body = {
        "items": [
            {"widgetId": "by-client", "query": {"metric": "hours", "dimensions": ["client"]}},
            {"widgetId": "by-person", "query": {"metric": "hours", "dimensions": ["person"]}},
        ],
        "globalFilters": {"dateTo": "2026-01-31", "clientIds": [CLIENT]},
    }

    by_client, by_person = (await client.post("/api/query", json=body)).json()["results"]

    assert by_client["rows"] == [["Synthetic Client", 20.0]]
    assert by_client["filterNotes"] == []
    assert by_person["filterNotes"] == ["filter_not_applicable:client"]
    assert sorted(r[1] for r in by_person["rows"]) == [6.0, 14.0]  # the date filter still applies


@pytest.mark.req("REQ-024")
@pytest.mark.parametrize("metric", ["utilization", "unknown_metric"])
async def test_req024_deferred_and_unknown_metrics_return_422(
    client: httpx.AsyncClient, metric: str
) -> None:
    response = await client.post(
        "/api/query", json={"items": [{"widgetId": "w", "query": {"metric": metric}}]}
    )

    assert response.status_code == 422
    assert response.headers["content-type"].startswith("application/problem+json")


@pytest.mark.req("REQ-071")
async def test_req071_etag_gives_304_until_the_last_sync_time_changes(
    client: httpx.AsyncClient,
    migrated_url: str,  # noqa: F811
) -> None:
    etag = (await client.post("/api/query", json=_BODY)).headers["etag"]

    again = await client.post("/api/query", json=_BODY, headers={"If-None-Match": etag})
    other = {"items": [{"widgetId": "w1", "query": {"metric": "hours"}}]}
    changed_spec = await client.post("/api/query", json=other, headers={"If-None-Match": etag})

    assert again.status_code == 304
    assert again.content == b""
    assert again.headers["etag"] == etag
    assert changed_spec.status_code == 200

    owner = create_engine(migrated_url)
    with owner.begin() as conn:
        conn.execute(text("UPDATE app.sync_run SET ended_at = ended_at + interval '1 hour'"))
    owner.dispose()
    after = await client.post("/api/query", json=_BODY, headers={"If-None-Match": etag})
    assert after.status_code == 200
    assert after.headers["etag"] != etag


@pytest.mark.req("REQ-071")
async def test_req071_etag_changes_with_the_date_because_overdue_figures_follow_the_date(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("aiad.api.query._today", lambda: date(2026, 2, 3))
    etag = (await client.post("/api/query", json=_BODY)).headers["etag"]
    same_day = await client.post("/api/query", json=_BODY, headers={"If-None-Match": etag})

    monkeypatch.setattr("aiad.api.query._today", lambda: date(2026, 2, 4))
    next_day = await client.post("/api/query", json=_BODY, headers={"If-None-Match": etag})

    assert same_day.status_code == 304
    assert next_day.status_code == 200
    assert next_day.headers["etag"] != etag


@pytest.mark.req("REQ-071")
async def test_req071_etag_changes_when_an_aggregate_refresh_rebuilds_the_data_after_the_same_sync(
    client: httpx.AsyncClient,
    query_db: str,
) -> None:
    owner = create_engine(query_db)
    job = (
        "INSERT INTO app.job (tenant_id, lane, kind, status, finished_at)"
        " VALUES (:t, 'high', 'aggregate.refresh', :s, :f)"
    )
    with owner.begin() as conn:
        conn.execute(text(job), {"t": T, "s": "done", "f": "2026-02-01T10:05:00Z"})
    first = await client.post("/api/query", json=_BODY)

    # Same sync, new booking, rebuilt aggregates, newer finished refresh job.
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO core.time_entry (tenant_id, source, source_id, person_id, project_id,"
                " entry_date, hours, billable) SELECT :t, 'moco', 'late', person_id, project_id,"
                " '2026-02-03', 1, true FROM core.time_entry WHERE source_id = 't6'"
            ),
            {"t": T},
        )
        conn.execute(text(job), {"t": T, "s": "done", "f": "2026-02-01T10:10:00Z"})
    worker = create_async_engine(role_url(query_db, "aiad_worker", "AIAD_WORKER_DB_PASSWORD"))
    await run_job(worker, T, lambda s: refresh_hours(s, AS_OF))
    await worker.dispose()
    second = await client.post(
        "/api/query", json=_BODY, headers={"If-None-Match": first.headers["etag"]}
    )
    # An open refresh job changes the tag too: the data may be about to change.
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.job (tenant_id, lane, kind)"
                " VALUES (:t, 'high', 'aggregate.refresh')"
            ),
            {"t": T},
        )
    third = await client.post("/api/query", json=_BODY)
    owner.dispose()

    assert second.status_code == 200
    assert second.json()["results"][0]["rows"] == [["Synthetic Client", 31.0]]
    assert second.headers["etag"] != first.headers["etag"]
    assert third.headers["etag"] != second.headers["etag"]


@pytest.mark.req("REQ-027")
async def test_req027_client_filter_on_a_kpi_returns_only_that_clients_hours(
    client: httpx.AsyncClient,
) -> None:
    other_client = "00000000-0000-0000-0000-0000000000aa"
    body = {
        "items": [{"widgetId": "kpi", "query": {"metric": "hours"}}],
        "globalFilters": {"clientIds": [other_client]},
    }

    result = (await client.post("/api/query", json=body)).json()["results"][0]

    assert result["rows"] == [[0]]  # no hours for another client
    assert result["filterNotes"] == []
    body["globalFilters"] = {"clientIds": [CLIENT]}
    result = (await client.post("/api/query", json=body)).json()["results"][0]
    assert result["rows"] == [[30.0]]
    assert result["rowKeys"] is None  # a total has no row key


@pytest.mark.req("REQ-027")
async def test_req027_date_filter_counts_the_selected_days_only(client: httpx.AsyncClient) -> None:
    def body(**dates: str) -> dict[str, Any]:
        return {
            "items": [{"widgetId": "kpi", "query": {"metric": "hours"}}],
            "globalFilters": dates,
        }

    async def hours(**dates: str) -> Any:
        return (await client.post("/api/query", json=body(**dates))).json()["results"][0]["rows"]

    assert await hours(dateFrom="2026-01-06", dateTo="2026-01-06") == [[6.0]]  # 4 h and 2 h
    assert await hours(dateFrom="2026-01-06", dateTo="2026-01-07") == [[8.0]]
    assert await hours(dateFrom="2026-01-07") == [[12.0]]  # 2 h and the 10 h of February
    assert await hours(dateTo="2026-01-05") == [[12.0]]  # 8 h and 4 h


@pytest.mark.req("REQ-027")
async def test_req027_hours_per_team_show_team_names_and_a_row_for_people_in_no_team(
    client: httpx.AsyncClient, query_db: str
) -> None:
    body = {"items": [{"widgetId": "t", "query": {"metric": "hours", "dimensions": ["team"]}}]}
    with_team = (await client.post("/api/query", json=body)).json()["results"][0]
    owner = create_engine(query_db)
    with owner.begin() as conn:
        conn.execute(text("DELETE FROM core.team_member WHERE person_id = :b"), {"b": B})
    owner.dispose()

    result = (await client.post("/api/query", json=body)).json()["results"][0]

    assert with_team["rows"] == [["Synthetic Team", 30.0]]
    assert with_team["rowKeys"] == [TEAM]
    # Person B left the team: the 6 h stay in the list, so the teams still sum to the total.
    assert result["rows"] == [["No team", 6.0], ["Synthetic Team", 24.0]]
    assert result["rowKeys"] == [None, TEAM]


@pytest.mark.req("REQ-034")
async def test_req034_kpi_with_compare_to_returns_the_comparison_period_rows(
    client: httpx.AsyncClient,
) -> None:
    def item(**fields: object) -> dict[str, Any]:
        return {"items": [{"widgetId": "k", "query": {"metric": "hours", **fields}}]}

    shown = await client.post(
        "/api/query", json=item(time_range="2026-02", compare_to="previous_period")
    )
    plain = await client.post("/api/query", json=item(time_range="2026-02"))
    grouped = await client.post(
        "/api/query", json=item(dimensions=["person"], compare_to="2026-01")
    )

    result = shown.json()["results"][0]
    assert result["rows"] == [[10.0]]
    assert result["compareRows"] == [[20.0]]  # January
    assert plain.json()["results"][0]["compareRows"] is None
    assert grouped.status_code == 422


@pytest.mark.req("REQ-034")
async def test_req034_relative_compare_without_a_period_gives_null_rows_next_to_a_plain_widget(
    client: httpx.AsyncClient,
) -> None:
    body = {
        "items": [
            {"widgetId": "k", "query": {"metric": "hours", "compare_to": "previous_period"}},
            {"widgetId": "p", "query": {"metric": "hours"}},
        ]
    }

    response = await client.post("/api/query", json=body)

    assert response.status_code == 200
    kpi, plain = response.json()["results"]
    assert kpi["compareRows"] is None
    assert "compare_needs_date_range" in kpi["filterNotes"]
    assert kpi["rows"] == plain["rows"]
    assert plain["compareRows"] is None


@pytest.mark.req("REQ-034")
async def test_req034_drilldown_and_export_of_a_compare_kpi_work(
    client: httpx.AsyncClient,
) -> None:
    query = {"metric": "hours", "time_range": "2026-02", "compare_to": "previous_period"}

    drill = await client.post("/api/query/drilldown", json={"query": query})
    export = await client.post("/api/query/export", json={"query": query})

    assert drill.status_code == 200
    assert export.status_code == 200


@pytest.mark.req("REQ-034")
async def test_req034_snapshot_kpi_with_compare_does_not_fail_the_batch(
    client: httpx.AsyncClient,
) -> None:
    body = {
        "items": [
            {"widgetId": "s", "query": {"metric": "pipeline", "compare_to": "previous_period"}},
            {"widgetId": "p", "query": {"metric": "hours"}},
        ]
    }

    response = await client.post("/api/query", json=body)

    assert response.status_code == 200
    snapshot, plain = response.json()["results"]
    assert snapshot["compareRows"] is None
    assert "compare_not_supported" in snapshot["filterNotes"]
    assert plain["rows"]
