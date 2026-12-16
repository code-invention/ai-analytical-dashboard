"""CSV export: formula escaping, table filter and sort, role check (REQ-025, REQ-053)."""

from typing import Any

import httpx
import pytest

from aiad.metrics.csv_export import escape_cell, to_csv
from aiad.metrics.table_rules import filter_rows, sort_rows
from db.conftest import migrated_url, owner_url  # noqa: F401
from metrics.test_curated_hours import CLIENT, B
from metrics.test_query_api import http_client, query_db  # noqa: F401

CRLF = chr(13) + chr(10)
_EXPORT = {"query": {"metric": "hours", "dimensions": ["client"]}}


@pytest.mark.req("REQ-025")
@pytest.mark.parametrize("first", ["=", "+", "-", "@", "\t", "\r"])
def test_req025_text_that_starts_like_a_formula_gets_an_apostrophe(first: str) -> None:
    assert escape_cell(f'{first}HYPERLINK("x")') == f'\'{first}HYPERLINK("x")'


@pytest.mark.req("REQ-025")
def test_req025_numbers_and_plain_text_stay_unchanged() -> None:
    assert [escape_cell(v) for v in (-5, 1.5, 30.0, None, "a=b")] == ["-5", "1.5", "30", "", "a=b"]


@pytest.mark.req("REQ-025")
def test_req025_csv_quotes_cells_and_escapes_the_header_too() -> None:
    out = to_csv(["=h", "n"], [["=SUM(A1,A2)", 2.0]])
    assert out == "'=h,n\r\n\"'=SUM(A1,A2)\",2\r\n"


_ROWS: list[list[Any]] = [["Acme", 1.5], ["acme Two", 10.0], ["Beta", None], ["Zed", 15.0]]


@pytest.mark.req("REQ-025")
def test_req025_filter_is_case_insensitive_and_matches_the_browser_text() -> None:
    assert filter_rows(_ROWS, "ACME") == [_ROWS[0], _ROWS[1]]
    assert filter_rows(_ROWS, "1.5") == [_ROWS[0]]
    assert filter_rows(_ROWS, "10") == [_ROWS[1]]  # 10.0 reads "10" in the browser
    assert filter_rows(_ROWS, "10.0") == []
    assert filter_rows(_ROWS, "none") == []  # a null cell never matches
    assert filter_rows(_ROWS, "") == _ROWS


_NATURAL: list[list[Any]] = [
    ["x10"],
    ["X2"],
    ["10ab"],
    ["1a2b"],
    ["b"],
    [None],
    ["A"],
    [True],
    [3.5],
    [-1],
]


@pytest.mark.req("REQ-025")
def test_req025_sort_is_natural_for_text_and_numeric_for_numbers() -> None:
    asc = [r[0] for r in sort_rows(_NATURAL, 0, "asc")]
    # Numbers first, then text without case; true reads as the text "true"; null last
    assert asc == [-1, 3.5, "1a2b", "10ab", "A", "b", True, "X2", "x10", None]
    desc = [r[0] for r in sort_rows(_NATURAL, 0, "desc")]
    assert desc == ["x10", "X2", True, "b", "A", "10ab", "1a2b", 3.5, -1, None]


@pytest.mark.req("REQ-025")
def test_req025_sort_orders_a_decimal_column_by_value_with_nulls_last() -> None:
    assert [r[1] for r in sort_rows(_ROWS, 1, "asc")] == [1.5, 10.0, 15.0, None]
    assert [r[1] for r in sort_rows(_ROWS, 1, "desc")] == [15.0, 10.0, 1.5, None]
    assert [r[0] for r in sort_rows(_ROWS, 0, "asc")] == ["Acme", "acme Two", "Beta", "Zed"]


@pytest.mark.req("REQ-025")
def test_req025_filter_matches_a_boolean_as_javascript_text() -> None:
    assert filter_rows([[True], [False]], "TRU") == [[True]]


@pytest.fixture
async def client(query_db: str):  # type: ignore[no-untyped-def]  # noqa: F811
    async with http_client(query_db) as http:
        yield http


@pytest.mark.req("REQ-025")
async def test_req025_export_returns_csv_of_the_widget_rows(client: httpx.AsyncClient) -> None:
    response = await client.post("/api/query/export", json=_EXPORT)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    lines = response.text.split("\r\n")
    # The file holds what the table shows: the name of the client, not its ID.
    assert lines[0] == "client,hours"
    assert lines[1] == "Synthetic Client,30"
    assert CLIENT not in response.text


@pytest.mark.req("REQ-025")
async def test_req025_export_applies_table_filter_and_sort(client: httpx.AsyncClient) -> None:
    by_person = {"query": {"metric": "hours", "dimensions": ["person"]}}
    booked = [{**by_person, "sort": {"column": "hours", "direction": d}} for d in ("asc", "desc")]
    asc, desc = [(await client.post("/api/query/export", json=b)).text for b in booked]
    filtered = await client.post("/api/query/export", json={**by_person, "tableFilter": "zzz"})
    both = {**by_person, "tableFilter": "person", "sort": booked[1]["sort"]}
    one = {**both, "tableFilter": "PERSON B"}
    by_id = (await client.post("/api/query/export", json={**both, "tableFilter": B})).text
    all_rows = (await client.post("/api/query/export", json=both)).text
    only_b = (await client.post("/api/query/export", json=one)).text

    def booked_hours(csv_text: str) -> list[str]:
        return [line.split(",")[1] for line in csv_text.split(CRLF)[1:-1]]

    assert booked_hours(asc) == ["6", "24"]
    assert booked_hours(desc) == ["24", "6"]
    assert booked_hours(all_rows) == ["24", "6"]  # the filter keeps both, the sort orders them
    assert [line.split(",") for line in only_b.split(CRLF)[1:-1]] == [["Person B", "6"]]
    assert by_id == asc.split(CRLF)[0] + CRLF  # the ID of a row is not a cell of the file
    assert filtered.text == asc.split(CRLF)[0] + CRLF  # header only


@pytest.mark.req("REQ-025")
async def test_req025_export_rejects_an_unknown_sort_column(client: httpx.AsyncClient) -> None:
    response = await client.post("/api/query/export", json={**_EXPORT, "sort": {"column": "nope"}})

    assert response.status_code == 422


@pytest.mark.req("REQ-053")
async def test_req053_export_needs_the_management_role(query_db: str) -> None:  # noqa: F811
    async with http_client(query_db, roles=("admin",)) as admin:
        assert (await admin.post("/api/query/export", json=_EXPORT)).status_code == 403
