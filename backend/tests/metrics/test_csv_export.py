"""CSV export: formula escaping, table filter and sort, role check (REQ-025, REQ-053)."""

from typing import Any

import httpx
import pytest

from aiad.metrics.csv_export import escape_cell, to_csv
from aiad.metrics.table_rules import filter_rows, sort_rows
from db.conftest import migrated_url, owner_url  # noqa: F401
from metrics.test_curated_hours import CLIENT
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


@pytest.mark.req("REQ-025")
def test_req025_sort_is_numeric_with_nulls_last_in_both_directions() -> None:
    assert [r[1] for r in sort_rows(_ROWS, 1, "asc")] == [1.5, 10.0, 15.0, None]
    assert [r[1] for r in sort_rows(_ROWS, 1, "desc")] == [15.0, 10.0, 1.5, None]
    assert [r[0] for r in sort_rows(_ROWS, 0, "asc")] == ["Acme", "acme Two", "Beta", "Zed"]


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
    assert lines[0].split(",")[0] == "client"
    assert lines[1] == f"{CLIENT},30,26"


@pytest.mark.req("REQ-025")
async def test_req025_export_applies_table_filter_and_sort(client: httpx.AsyncClient) -> None:
    by_person = {"query": {"metric": "hours", "dimensions": ["person"]}}
    booked = [
        {**by_person, "sort": {"column": "booked_hours", "direction": d}} for d in ("asc", "desc")
    ]
    asc, desc = [(await client.post("/api/query/export", json=b)).text for b in booked]
    filtered = await client.post("/api/query/export", json={**by_person, "tableFilter": "zzz"})

    def booked_hours(csv_text: str) -> list[str]:
        return [line.split(",")[1] for line in csv_text.split(CRLF)[1:-1]]

    assert booked_hours(asc) == ["6", "14"]
    assert booked_hours(desc) == ["14", "6"]
    assert filtered.text == asc.split(CRLF)[0] + CRLF  # header only


@pytest.mark.req("REQ-025")
async def test_req025_export_rejects_an_unknown_sort_column(client: httpx.AsyncClient) -> None:
    response = await client.post("/api/query/export", json={**_EXPORT, "sort": {"column": "nope"}})

    assert response.status_code == 422


@pytest.mark.req("REQ-053")
async def test_req053_export_needs_the_management_role(query_db: str) -> None:  # noqa: F811
    async with http_client(query_db, roles=("admin",)) as admin:
        assert (await admin.post("/api/query/export", json=_EXPORT)).status_code == 403
