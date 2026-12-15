"""Replace a dataset on re-upload; use it in widgets and in the query_dataset tool (AIAD-198)."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from langchain_core.messages import AIMessage, ToolMessage
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine

from aiad.agent.data_blocks import data_block
from aiad.agent.stream import turn_sources
from aiad.agent.tools.query_dataset import build_query_dataset_tool
from aiad.tenancy.context import TenantContext, tenant_session
from aiad.uploads import mapping as m
from aiad.uploads.mapping import UnreadableFileError
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_url
from uploads.test_mapping import CSV, KEEP, _confirm, _query, _upload
from uploads.test_upload import OTHER, USER, T, client_as

pytestmark = pytest.mark.integration

NEW_CSV = b"Name,IBAN,Geburtsdatum,Salary,Hours\nGamma Test,XX00 FAKE 0000 0003,1900-01-03,FAKE,7\n"


@pytest.fixture
def db(migrated_url: str) -> Iterator[str]:  # noqa: F811
    owner = create_engine(migrated_url)

    def clean() -> None:
        with owner.begin() as conn:
            conn.execute(text("DELETE FROM core.dataset_row"))
            conn.execute(text("DELETE FROM core.dataset"))
            conn.execute(text("DELETE FROM app.upload"))

    clean()
    yield migrated_url
    clean()
    owner.dispose()


async def _first(http: Any, data: bytes = CSV, name: str = "hours.csv") -> str:
    upload = await _upload(http, data, name)
    response = await http.put(f"/api/uploads/{upload}/mapping", json=_confirm(KEEP))
    assert response.status_code == 200
    return str(response.json()["datasetId"])


async def _widget(http: Any, dataset: str) -> dict[str, Any]:
    body = {"items": [{"widgetId": "w1", "query": {"dataset": dataset}}]}
    response = await http.post("/api/query", json=body)
    assert response.status_code == 200, response.text
    return dict(response.json()["results"][0])


@pytest.mark.req("REQ-048")
async def test_req048_a_re_upload_replaces_all_rows_of_the_dataset(db: str, tmp_path: Path) -> None:
    async with client_as(db, tmp_path) as http:
        dataset = await _first(http)
        before = await _widget(http, dataset)
        second = await _upload(http, NEW_CSV, "hours.csv")
        body = {**_confirm(KEEP), "replaceDatasetId": dataset}
        replaced = await http.put(f"/api/uploads/{second}/mapping", json=body)
        after = await _widget(http, dataset)
        listed = (await http.get("/api/datasets")).json()
    assert replaced.status_code == 200
    assert replaced.json()["datasetId"] == dataset
    assert replaced.json()["rows"] == 1
    assert before["rows"] == [["Alpha Test", 3.5], ["Beta Test", 4.0]]
    assert after["rows"] == [["Gamma Test", 7.0]]
    assert [(d["id"], d["rowCount"]) for d in listed] == [(dataset, 1)]
    assert _query(db, "SELECT count(*) FROM core.dataset")[0][0] == 1
    assert _query(db, "SELECT count(*) FROM core.dataset_row")[0][0] == 1


@pytest.mark.req("REQ-048")
async def test_req048_a_replace_of_an_unknown_or_foreign_dataset_changes_nothing(
    db: str, tmp_path: Path
) -> None:
    async with client_as(db, tmp_path, tenant=OTHER) as other:
        foreign = await _first(other)
    async with client_as(db, tmp_path) as http:
        upload = await _upload(http)
        for target in (foreign, "00000000-0000-0000-0000-0000000000ff"):
            body = {**_confirm(KEEP), "replaceDatasetId": target}
            response = await http.put(f"/api/uploads/{upload}/mapping", json=body)
            assert response.status_code == 404
        state = _query(db, "SELECT status FROM app.upload WHERE id = CAST(:i AS uuid)", i=upload)
    assert [r[0] for r in state] == ["received"]
    assert _query(db, "SELECT count(*) FROM core.dataset_row")[0][0] == 2  # the foreign rows


@pytest.mark.req("REQ-048")
async def test_req048_the_replace_function_refuses_a_caller_without_management(db: str) -> None:
    engine = create_async_engine(role_url(db, "aiad_app", "AIAD_APP_DB_PASSWORD"))
    with pytest.raises(DBAPIError, match="role management required"):
        async with tenant_session(engine, TenantContext(T, USER, ("admin",))) as session:
            await session.execute(
                text("SELECT core.replace_dataset(gen_random_uuid(), '{}'::jsonb)")
            )
    await engine.dispose()


@pytest.mark.req("REQ-049")
async def test_req049_a_widget_query_returns_the_rows_with_dataset_name_and_upload_date(
    db: str, tmp_path: Path
) -> None:
    async with client_as(db, tmp_path) as http:
        dataset = await _first(http)
        result = await _widget(http, dataset)
        listed = (await http.get("/api/datasets")).json()
        unknown = await http.post(
            "/api/query",
            json={
                "items": [
                    {"widgetId": "w", "query": {"dataset": "0" * 8 + "-0000" * 3 + "-" + "0" * 12}}
                ]
            },
        )
    assert [c["name"] for c in result["columns"]] == ["person", "hours"]
    assert result["freshness"][0]["source"] == listed[0]["name"]
    assert result["freshness"][0]["lastSuccessAt"] == listed[0]["uploadedAt"]
    assert listed[0]["columns"] == [
        {"name": "person", "type": "text"},
        {"name": "hours", "type": "number"},
    ]
    assert unknown.status_code == 422


@pytest.mark.req("REQ-049")
async def test_req049_the_agent_tool_lists_and_reads_a_dataset_as_aiad_ai(
    db: str, tmp_path: Path
) -> None:
    async with client_as(db, tmp_path) as http:
        dataset = await _first(http)
    async with client_as(db, tmp_path, tenant=OTHER) as other:
        await _first(other, NEW_CSV, "other.csv")
    engine = create_async_engine(role_url(db, "aiad_app", "AIAD_APP_DB_PASSWORD"))
    context = TenantContext(T, USER, ("management",))
    tool = build_query_dataset_tool(lambda: tenant_session(engine, context), T)
    listing = await tool.ainvoke({})
    read = await tool.ainvoke({"dataset": listing["datasets"][0]["name"], "limit": 1})
    by_id = await tool.ainvoke({"dataset": dataset})
    missing = await tool.ainvoke({"dataset": "nope"})
    await engine.dispose()
    assert [d["id"] for d in listing["datasets"]] == [dataset]  # not the other tenant's
    assert read["columns"] == ["person", "hours"]
    assert read["rows"] == [["Alpha Test", 3.5]]
    assert (read["rowCount"], read["truncated"]) == (2, True)
    assert read["freshness"][0]["source"] == listing["datasets"][0]["name"]
    assert read["freshness"][0]["lastSuccessAt"] == listing["datasets"][0]["uploadedAt"]
    assert len(by_id["rows"]) == 2
    assert "error" in missing


@pytest.mark.req("REQ-048")
async def test_req048_a_replace_keeps_nothing_of_a_dropped_column_that_has_a_name_and_a_type(
    db: str, tmp_path: Path
) -> None:
    named_drop = [
        {**c, "name": "iban", "type": "text"} if c.get("drop") and c["index"] == 1 else c
        for c in KEEP
    ]
    async with client_as(db, tmp_path) as http:
        dataset = await _first(http)
        second = await _upload(http, NEW_CSV, "hours.csv")
        body = {**_confirm(named_drop), "replaceDatasetId": dataset}
        replaced = await http.put(f"/api/uploads/{second}/mapping", json=body)
        listed = (await http.get("/api/datasets")).json()
    assert replaced.status_code == 200
    assert listed[0]["columns"] == [
        {"name": "person", "type": "text"},
        {"name": "hours", "type": "number"},
    ]
    stored = str(_query(db, "SELECT mapping FROM core.dataset")) + str(
        _query(db, "SELECT data FROM core.dataset_row")
    )
    assert "iban" not in stored
    assert "XX00 FAKE" not in stored


@pytest.mark.req("REQ-048")
async def test_req048_a_replace_with_fewer_rows_leaves_no_old_row(db: str, tmp_path: Path) -> None:
    many = b"Name,IBAN,Geburtsdatum,Salary,Hours\n" + b"".join(
        f"Row {n} Test,X,1900-01-01,F,{n}\n".encode() for n in range(1, 6)
    )
    async with client_as(db, tmp_path) as http:
        dataset = await _first(http, many)
        second = await _upload(http, NEW_CSV, "hours.csv")
        body = {**_confirm(KEEP), "replaceDatasetId": dataset}
        assert (await http.put(f"/api/uploads/{second}/mapping", json=body)).status_code == 200
        result = await _widget(http, dataset)
    assert result["rows"] == [["Gamma Test", 7.0]]
    numbers = _query(db, "SELECT row_number FROM core.dataset_row")
    assert [r[0] for r in numbers] == [1]


@pytest.mark.req("REQ-049")
async def test_req049_a_dataset_above_1000_rows_reports_the_true_count_and_pages(
    db: str, tmp_path: Path
) -> None:
    big = b"Name,IBAN,Geburtsdatum,Salary,Hours\n" + b"".join(
        f"Row {n:04d} Test,X,1900-01-01,F,{n}\n".encode() for n in range(1, 1206)
    )
    async with client_as(db, tmp_path) as http:
        dataset = await _first(http, big)
        whole = await _widget(http, dataset)
        body = {
            "items": [
                {
                    "widgetId": "w",
                    "query": {"dataset": dataset},
                    "table": {"page": 2, "pageSize": 100},
                }
            ]
        }
        paged = (await http.post("/api/query", json=body)).json()["results"][0]
    assert (whole["totalRows"], len(whole["rows"]), whole["truncated"]) == (1205, 1000, True)
    assert (paged["totalRows"], len(paged["rows"]), paged["truncated"]) == (1205, 100, False)


@pytest.mark.req("REQ-049")
@pytest.mark.parametrize(
    "extra",
    [{"dimensions": ["person"]}, {"filters": {"client": "x"}}, {"time_range": "2026-01"}],
)
async def test_req049_a_dataset_query_takes_no_dimension_filter_or_time_range(
    db: str, tmp_path: Path, extra: dict[str, Any]
) -> None:
    async with client_as(db, tmp_path) as http:
        dataset = await _first(http)
        body = {"items": [{"widgetId": "w", "query": {"dataset": dataset, **extra}}]}
        response = await http.post("/api/query", json=body)
    assert response.status_code == 422


@pytest.mark.req("REQ-049")
async def test_req049_export_and_drill_down_refuse_a_dataset_query_with_a_clear_message(
    db: str, tmp_path: Path
) -> None:
    async with client_as(db, tmp_path) as http:
        dataset = await _first(http)
        for path in ("/api/query/export", "/api/query/drilldown"):
            response = await http.post(path, json={"query": {"dataset": dataset}})
            assert response.status_code == 422
            assert "dataset query cannot be" in response.json()["detail"]


@pytest.mark.req("REQ-049")
async def test_req049_global_filters_are_listed_in_the_filter_notes_of_a_dataset(
    db: str, tmp_path: Path
) -> None:
    async with client_as(db, tmp_path) as http:
        dataset = await _first(http)
        body = {
            "items": [{"widgetId": "w", "query": {"dataset": dataset}}],
            "globalFilters": {
                "dateFrom": "2026-01-01",
                "clientIds": ["00000000-0000-0000-0000-0000000000aa"],
            },
        }
        result = (await http.post("/api/query", json=body)).json()["results"][0]
    assert result["filterNotes"] == ["filter_not_applicable:date", "filter_not_applicable:client"]
    assert len(result["rows"]) == 2


@pytest.mark.req("REQ-049")
async def test_req049_a_foreign_or_malformed_dataset_id_gives_422_and_never_a_500(
    db: str, tmp_path: Path
) -> None:
    async with client_as(db, tmp_path, tenant=OTHER) as other:
        foreign = await _first(other)
    async with client_as(db, tmp_path) as http:
        for wanted in (foreign, "-" * 36, "0123456789abcdef0123456789abcdef----"):
            body = {"items": [{"widgetId": "w", "query": {"dataset": wanted}}]}
            response = await http.post("/api/query", json=body)
            assert response.status_code == 422
        assert (await http.get("/api/datasets")).json() == []


@pytest.mark.req("REQ-048")
async def test_req048_the_replace_function_refuses_a_dataset_without_a_claimed_upload(
    db: str, tmp_path: Path
) -> None:
    async with client_as(db, tmp_path) as http:
        dataset = await _first(http)
    engine = create_async_engine(role_url(db, "aiad_app", "AIAD_APP_DB_PASSWORD"))
    try:
        with pytest.raises(DBAPIError, match="claimed upload"):
            async with tenant_session(engine, TenantContext(T, USER, ("management",))) as session:
                await session.execute(
                    text("SELECT core.replace_dataset(CAST(:d AS uuid), '{}'::jsonb)"),
                    {"d": dataset},
                )
    finally:
        await engine.dispose()
    assert _query(db, "SELECT count(*) FROM core.dataset_row")[0][0] == 2


@pytest.mark.req("REQ-049")
async def test_req049_the_sources_event_shows_dataset_name_and_upload_date(
    db: str, tmp_path: Path
) -> None:
    async with client_as(db, tmp_path) as http:
        dataset = await _first(http)
    engine = create_async_engine(role_url(db, "aiad_app", "AIAD_APP_DB_PASSWORD"))
    context = TenantContext(T, USER, ("management",))
    tool = build_query_dataset_tool(lambda: tenant_session(engine, context), T)
    result = await tool.ainvoke({"dataset": dataset})
    await engine.dispose()
    messages = [
        AIMessage("", tool_calls=[{"name": "query_dataset", "args": {}, "id": "q1"}]),
        ToolMessage(
            data_block("query_dataset", "q1", result), tool_call_id="q1", name="query_dataset"
        ),
    ]
    sources = turn_sources(messages)
    assert sources is not None
    entry = sources["freshness"][0]
    assert entry["source"] == result["dataset"]
    assert entry["lastSuccessAt"] == result["freshness"][0]["lastSuccessAt"]


@pytest.mark.req("REQ-049")
async def test_req049_an_upper_case_dataset_id_reads_the_same_dataset(
    db: str, tmp_path: Path
) -> None:
    async with client_as(db, tmp_path) as http:
        dataset = await _first(http)
        result = await _widget(http, dataset.upper())
    assert len(result["rows"]) == 2


@pytest.mark.req("REQ-048")
async def test_req048_a_replace_whose_load_fails_keeps_the_old_rows_mapping_and_upload_date(
    db: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sql = "SELECT mapping, uploaded_at FROM core.dataset"

    def failing_rows(*_: Any) -> Any:  # the file breaks after the sample, in the load
        raise UnreadableFileError("The file could not be read as a table.")

    async with client_as(db, tmp_path) as http:
        dataset = await _first(http)
        before = _query(db, sql)
        second = await _upload(http, NEW_CSV, "hours.csv")
        monkeypatch.setattr(m, "iter_rows", failing_rows)
        body = {**_confirm(KEEP), "replaceDatasetId": dataset}
        response = await http.put(f"/api/uploads/{second}/mapping", json=body)
        monkeypatch.undo()
        after = await _widget(http, dataset)
    assert response.status_code == 422
    assert [tuple(r) for r in _query(db, sql)] == [tuple(r) for r in before]
    assert after["rows"] == [["Alpha Test", 3.5], ["Beta Test", 4.0]]
    state = _query(db, "SELECT status FROM app.upload WHERE id = CAST(:i AS uuid)", i=second)
    assert [r[0] for r in state] == ["received"]
