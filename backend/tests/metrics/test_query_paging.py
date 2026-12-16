"""Server-side sort, filter and paging of table results (REQ-025, REQ-066; AIAD-437)."""

from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import create_async_engine

from aiad.api.query import QueryItem
from aiad.metrics import table_page
from aiad.metrics.refresh import refresh_hours
from aiad.tenancy.worker import run_job
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_url
from metrics.test_curated_hours import AS_OF, P1, T
from metrics.test_query_api import http_client, query_db  # noqa: F401

pytestmark = pytest.mark.integration

_PEOPLE = 1500
_ADD_PEOPLE = """
INSERT INTO core.person (id, tenant_id, name)
  SELECT ('00000000-0000-0000-1000-' || lpad(n::text, 12, '0'))::uuid, :t, 'Synthetic ' || n
  FROM generate_series(1, :n) AS n;
INSERT INTO core.time_entry
  (tenant_id, source, source_id, person_id, project_id, entry_date, hours, billable)
  SELECT :t, 'moco', 'bulk' || n, ('00000000-0000-0000-1000-' || lpad(n::text, 12, '0'))::uuid,
    :p, '2026-01-10', 1 + n % 7, true
  FROM generate_series(1, :n) AS n
"""


def _literal(cell: str | None) -> str:
    return "NULL" if cell is None else "'" + cell.replace("'", "''") + "'"


def _body(table: dict[str, Any] | None, dims: tuple[str, ...] = ("person",)) -> dict[str, Any]:
    item: dict[str, Any] = {"widgetId": "w", "query": {"metric": "hours", "dimensions": list(dims)}}
    if table is not None:
        item["table"] = table
    return {"items": [item]}


@pytest.fixture
async def big(query_db: str) -> AsyncIterator[httpx.AsyncClient]:  # noqa: F811
    """The seeded tenant plus 1,500 synthetic people with 1 to 7 hours each (many equal values)."""
    owner = create_engine(query_db)
    with owner.begin() as conn:
        for statement in _ADD_PEOPLE.split(";"):
            conn.execute(text(statement), {"t": T, "n": _PEOPLE, "p": P1})
    owner.dispose()
    worker = create_async_engine(role_url(query_db, "aiad_worker", "AIAD_WORKER_DB_PASSWORD"))
    await run_job(worker, T, lambda s: refresh_hours(s, AS_OF))
    await worker.dispose()
    async with http_client(query_db) as http:
        yield http


async def _result(http: httpx.AsyncClient, table: dict[str, Any] | None) -> dict[str, Any]:
    response = await http.post("/api/query", json=_body(table))
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()["results"][0]
    return result


@pytest.mark.req("REQ-025")
async def test_req025_pages_hold_the_rows_in_order_with_the_total(big: httpx.AsyncClient) -> None:
    sort = {"column": "person"}
    first = await _result(big, {"page": 1, "pageSize": 50, "sort": sort})
    middle = await _result(big, {"page": 2, "pageSize": 50, "sort": sort})
    last = await _result(big, {"page": 31, "pageSize": 50, "sort": sort})
    past = await _result(big, {"page": 40, "pageSize": 50, "sort": sort})

    total = _PEOPLE + 2  # plus the two seeded people
    assert [len(r["rows"]) for r in (first, middle, last, past)] == [50, 50, total - 1500, 0]
    assert all(r["totalRows"] == total for r in (first, middle, last, past))
    ids = [row[0] for r in (first, middle) for row in r["rows"]]
    assert ids == sorted(ids) and len(set(ids)) == 100  # no row twice
    assert not first["truncated"] and past["columns"]


@pytest.mark.req("REQ-025")
@pytest.mark.parametrize("direction", ["asc", "desc"])
async def test_req025_sort_by_number_and_id_in_both_directions(
    big: httpx.AsyncClient, direction: str
) -> None:
    by_hours = await _result(
        big,
        {"page": 1, "pageSize": 100, "sort": {"column": "hours", "direction": direction}},
    )
    by_name = await _result(
        big, {"page": 1, "pageSize": 100, "sort": {"column": "person", "direction": direction}}
    )

    hours = [row[1] for row in by_hours["rows"]]
    names = [row[0] for row in by_name["rows"]]
    assert hours == sorted(hours, reverse=direction == "desc")
    assert names == sorted(names, reverse=direction == "desc")


@pytest.mark.req("REQ-025")
async def test_req025_equal_sort_values_give_a_total_order_across_pages(
    big: httpx.AsyncClient,
) -> None:
    sort = {"column": "hours", "direction": "desc"}  # about 214 people share each value
    seen: list[str] = []
    for page in range(1, 17):
        result = await _result(big, {"page": page, "pageSize": 100, "sort": sort})
        assert len(result["rowKeys"]) == len(result["rows"])
        seen += result["rowKeys"]

    assert len(seen) == _PEOPLE + 2
    assert len(set(seen)) == len(seen)


@pytest.mark.req("REQ-025")
async def test_req025_filter_matches_the_cell_text_case_insensitive(big: httpx.AsyncClient) -> None:
    key = "00000000-0000-0000-1000-000000001042"
    mixed = await _result(big, {"page": 1, "pageSize": 10, "filter": "synthetic 1042"})
    upper = await _result(big, {"page": 1, "pageSize": 10, "filter": "SYNTHETIC 1042"})
    by_key = await _result(big, {"page": 1, "pageSize": 10, "filter": key})
    blank = await _result(big, {"page": 1, "pageSize": 10, "filter": "   "})

    assert mixed["totalRows"] == 1 and mixed["rows"][0][0] == "Synthetic 1042"
    assert mixed["rowKeys"] == [key]
    assert upper["rows"] == mixed["rows"]
    assert by_key["totalRows"] == 0  # the filter reads the cells that the table shows, not the key
    assert blank["totalRows"] == _PEOPLE + 2  # a blank filter is no filter


@pytest.mark.req("REQ-025")
async def test_req025_unknown_sort_column_gives_422_and_runs_no_query(
    big: httpx.AsyncClient,
) -> None:
    for column in ("nope", 'person"; DROP TABLE core.person; --', "person, 1"):
        response = await big.post(
            "/api/query", json=_body({"page": 1, "pageSize": 10, "sort": {"column": column}})
        )
        assert response.status_code == 422

    assert (await _result(big, {"page": 1, "pageSize": 10}))["totalRows"] == _PEOPLE + 2


@pytest.mark.req("REQ-025")
async def test_req025_sql_text_in_the_filter_is_data(big: httpx.AsyncClient) -> None:
    result = await _result(big, {"page": 1, "pageSize": 10, "filter": "'; DROP TABLE x; --"})

    assert result["totalRows"] == 0 and result["rows"] == []
    assert (await _result(big, {"page": 1, "pageSize": 10}))["totalRows"] == _PEOPLE + 2


@pytest.mark.req("REQ-025")
@pytest.mark.parametrize(
    ("page", "size", "message"),
    [(0, 10, "page"), (1001, 10, "page"), (1, 9, "pageSize"), (1, 101, "pageSize")],
)
async def test_req025_page_limits_give_422(
    big: httpx.AsyncClient, page: int, size: int, message: str
) -> None:
    response = await big.post("/api/query", json=_body({"page": page, "pageSize": size}))

    assert response.status_code == 422 and message in response.text
    long_filter = {"page": 1, "pageSize": 10, "filter": "x" * 201}
    assert (await big.post("/api/query", json=_body(long_filter))).status_code == 422


@pytest.mark.req("REQ-025")
async def test_req025_without_table_a_large_result_is_cut_at_1000_rows(
    big: httpx.AsyncClient,
) -> None:
    large = await _result(big, None)
    small = (await big.post("/api/query", json=_body(None, ("client",)))).json()["results"][0]

    assert len(large["rows"]) == 1000 and large["totalRows"] == _PEOPLE + 2
    assert large["truncated"] is True
    assert small["totalRows"] == 1 and small["truncated"] is False


@pytest.mark.req("REQ-066")
async def test_req066_total_rows_never_count_another_tenants_rows(
    big: httpx.AsyncClient,
    query_db: str,  # noqa: F811
) -> None:
    async with http_client(query_db, tenant="ew-tec") as other:
        result = await _result(other, {"page": 1, "pageSize": 10})

    assert result["totalRows"] == 1 and len(result["rows"]) == 1  # its one synthetic person


@pytest.mark.req("REQ-066")
async def test_req066_a_role_without_access_still_gets_403(query_db: str) -> None:  # noqa: F811
    async with http_client(query_db, roles=("admin",)) as admin:
        response = await admin.post("/api/query", json=_body({"page": 1, "pageSize": 10}))

    assert response.status_code == 403


@pytest.mark.req("REQ-025")
async def test_req025_two_pages_have_two_etags_and_a_repeat_gives_304(
    big: httpx.AsyncClient,
) -> None:
    one = await big.post("/api/query", json=_body({"page": 1, "pageSize": 10}))
    two = await big.post("/api/query", json=_body({"page": 2, "pageSize": 10}))
    sorted_one = await big.post(
        "/api/query", json=_body({"page": 1, "pageSize": 10, "sort": {"column": "person"}})
    )
    again = await big.post(
        "/api/query",
        json=_body({"page": 1, "pageSize": 10}),
        headers={"If-None-Match": one.headers["etag"]},
    )

    assert len({one.headers["etag"], two.headers["etag"], sorted_one.headers["etag"]}) == 3
    assert again.status_code == 304


@pytest.mark.req("REQ-025")
def test_req025_table_model_rejects_unknown_fields() -> None:
    base: dict[str, Any] = {"widgetId": "w", "query": {"metric": "hours"}}
    with pytest.raises(ValueError, match="extra"):
        QueryItem.model_validate({**base, "table": {"page": 1, "pageSize": 10, "sql": "x"}})


@pytest.mark.req("REQ-025")
def test_req025_text_column_sort_filter_and_escapes(migrated_url: str) -> None:  # noqa: F811
    """Text cells with %, _, a backslash and a quote; the filter and the sort work on them."""
    cells = ["O'Brien", "100%", "a_b", "axb", "back\\slash", "Select Ltd", "b", "B", None]
    values = ", ".join(f"({n}, {_literal(c)})" for n, c in enumerate(cells))
    sql = f"SELECT * FROM (VALUES {values}) AS v(n, label)"  # noqa: S608
    engine = create_engine(migrated_url)

    def run(needle: str, direction: Any = "asc") -> tuple[int, list[Any]]:
        built = table_page.build(sql, {}, ["n", "label"], sort=("label", direction), needle=needle)
        with engine.connect() as conn:
            return table_page.split(conn.execute(built.statement, built.params).all())

    assert [r[1] for r in run("o'br")[1]] == ["O'Brien"]
    assert [r[1] for r in run("%")[1]] == ["100%"]
    assert [r[1] for r in run("_")[1]] == ["a_b"]
    assert [r[1] for r in run("\\")[1]] == ["back\\slash"]
    assert [r[1] for r in run("SELECT")[1]] == ["Select Ltd"]
    assert run("; drop table x; --") == (0, [])
    labels = [r[1] for r in run("")[1]]
    assert labels[-1] is None and run("", "desc")[1][-1][1] is None  # NULLs last both ways
    engine.dispose()
