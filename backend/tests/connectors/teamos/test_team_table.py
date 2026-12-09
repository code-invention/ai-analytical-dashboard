"""TeamOS team table of a project page (AIAD-399, REQ-005, REQ-030, REQ-057, REQ-077)."""

from typing import Any

import httpx
import pytest
import respx

from aiad.connectors.teamos import mapping
from aiad.connectors.teamos.connector import POST_ALLOWLIST, TeamOsConnector
from aiad.safe_text import MAX_CELL_LENGTH, MAX_TEAM_ROWS, TEAM_FIELDS, clean_cell, clean_team
from aiad.sync.budget import RequestBudget
from aiad.sync.http import SourceClient
from connectors.teamos.test_project_sections import _heading, _project
from connectors.teamos.test_teamos import (
    BASE,
    HR,
    PROJECT_PROPS,
    PROJECTS_DB,
    collect,
    in_db,
    page,
    router,  # noqa: F401, F811
    uid,
)

TABLE_ID = uid(70)
EMAIL = "alex.contact@example.com"


def _row(*cells: str) -> dict[str, Any]:
    return {"type": "table_row", "table_row": {"cells": [[{"plain_text": c}] for c in cells]}}


def _table(header: bool = True) -> dict[str, Any]:
    return {"type": "table", "id": TABLE_ID, "table": {"has_column_header": header}}


HEADER = _row("Role", "Name", "Responsibilities", "Contact email")


def _blocks(header: bool = True) -> list[dict[str, Any]]:
    return [_heading("Team"), _table(header)]


async def _sync(
    router: respx.MockRouter,  # noqa: F811
    blocks: list[dict[str, Any]],
    rows: list[dict[str, Any]],
) -> tuple[dict[str, Any], list[str]]:
    connector, calls = _build_with_rows(router, blocks, rows)
    records = await collect(connector)
    return _project(records), calls


def _build_with_rows(
    router: respx.MockRouter,  # noqa: F811
    blocks: list[dict[str, Any]],
    rows: list[dict[str, Any]],
) -> tuple[TeamOsConnector, list[str]]:
    calls: list[str] = []
    project = page(1, in_db(PROJECTS_DB), PROJECT_PROPS)

    def respond(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/v1/search":
            return httpx.Response(200, json={"results": [project], "has_more": False})
        if path.endswith("/children"):
            calls.append(path)
            if TABLE_ID.replace("-", "") not in path.replace("-", ""):
                return httpx.Response(200, json={"results": blocks, "has_more": False})
            start = int(request.url.params.get("start_cursor") or 0)
            size = int(request.url.params["page_size"])
            more = start + size < len(rows)
            return httpx.Response(
                200,
                json={
                    "results": rows[start : start + size],
                    "has_more": more,
                    "next_cursor": str(start + size) if more else None,
                },
            )
        if path.startswith("/v1/databases/"):
            return httpx.Response(200, json={"parent": {"type": "workspace", "workspace": True}})
        return httpx.Response(404)

    router.route().mock(side_effect=respond)
    client = SourceClient(
        "notion",
        BASE,
        RequestBudget(limit=10_000, window_seconds=60),
        post_allowlist=POST_ALLOWLIST,
    )

    async def load() -> list[str]:
        return [HR]

    return TeamOsConnector(client, load, projects_database_id=PROJECTS_DB), calls


def _team(payload: dict[str, Any]) -> list[dict[str, Any]] | None:
    raw = payload["team"]
    if raw is None:
        return None
    return [{f: raw[f][i] for f in TEAM_FIELDS} for i in range(len(raw["name"]))]


@pytest.mark.req("REQ-005")
async def test_req005_every_row_is_stored_without_the_email_column(
    router: respx.MockRouter,  # noqa: F811
) -> None:
    rows = [
        HEADER,
        _row("Lead", "Alex Example", "Delivery", EMAIL),
        _row("Client sponsor", "Pat Example", "Approvals", "pat@example.com"),
    ]
    payload, calls = await _sync(router, _blocks(), rows)
    assert _team(payload) == [
        {"role": "Lead", "name": "Alex Example", "responsibilities": "Delivery"},
        {"role": "Client sponsor", "name": "Pat Example", "responsibilities": "Approvals"},
    ]
    assert "example.com" not in repr(payload)
    assert len(calls) == 2  # the page blocks and the table rows


@pytest.mark.req("REQ-005")
async def test_req005_101_rows_give_100_and_a_long_cell_is_cut_to_200(
    router: respx.MockRouter,  # noqa: F811
) -> None:
    rows = [HEADER, _row("Dev", "x" * 250, "r", "")]
    rows += [_row("Dev", f"Person {i}", "r", "") for i in range(100)]
    payload, _ = await _sync(router, _blocks(), rows)
    team = _team(payload) or []
    assert len(team) == MAX_TEAM_ROWS
    assert len(team[0]["name"]) == MAX_CELL_LENGTH and team[0]["name"].endswith("…")


@pytest.mark.req("REQ-005")
async def test_req005_cut_flag_is_true_when_the_last_page_goes_past_the_cap(
    router: respx.MockRouter,  # noqa: F811
) -> None:
    rows = [_row("Dev", f"Person {i}", "r", "") for i in range(150)]
    connector, _ = _build_with_rows(router, [], [])
    router.reset()
    router.route().mock(return_value=httpx.Response(200, json={"results": rows, "has_more": False}))
    blocks, cut = await connector._read_blocks(TABLE_ID, max_blocks=MAX_TEAM_ROWS + 1)
    assert len(blocks) == MAX_TEAM_ROWS + 1
    assert cut is True


@pytest.mark.req("REQ-011")
@pytest.mark.req("REQ-005")
async def test_req011_a_table_of_300_rows_makes_two_calls_and_keeps_100_rows(
    router: respx.MockRouter,  # noqa: F811
) -> None:
    rows = [HEADER] + [_row("Dev", f"Person {i}", "r", "") for i in range(299)]
    payload, calls = await _sync(router, _blocks(), rows)
    assert len(_team(payload) or []) == MAX_TEAM_ROWS
    assert len(calls) == 3  # the page blocks and at most two calls for the table


@pytest.mark.req("REQ-030")
@pytest.mark.parametrize("header", [False])
async def test_req030_a_table_without_a_header_row_gives_null(
    router: respx.MockRouter,  # noqa: F811
    header: bool,
) -> None:
    rows = [_row("Lead", "Alex Example", "Delivery", EMAIL)]
    payload, calls = await _sync(router, _blocks(header), rows)
    assert payload["team"] is None
    assert len(calls) == 1  # the rows are not even read


@pytest.mark.req("REQ-030")
async def test_req030_no_team_heading_or_no_table_gives_null(
    router: respx.MockRouter,  # noqa: F811
) -> None:
    rows = [HEADER, _row("Lead", "Alex Example", "Delivery", "")]
    payload, _ = await _sync(router, [_heading("Other"), _table()], rows)
    assert payload["team"] is None
    payload, _ = await _sync(router, [_heading("Team")], rows)
    assert payload["team"] is None


@pytest.mark.req("REQ-005")
async def test_req005_the_first_table_after_the_heading_is_used_not_the_first_table(
    router: respx.MockRouter,  # noqa: F811
) -> None:
    other = {"type": "table", "id": uid(71), "table": {"has_column_header": True}}
    para = {"type": "paragraph", "paragraph": {"rich_text": [{"plain_text": "text"}]}}
    blocks = [other, _heading("team "), para, _table()]
    rows = [HEADER, _row("Lead", "Alex Example", "Delivery", "")]
    payload, _ = await _sync(router, blocks, rows)
    assert [r["name"] for r in _team(payload) or []] == ["Alex Example"]


@pytest.mark.req("REQ-005")
async def test_req005_a_table_after_the_next_heading_is_not_the_team(
    router: respx.MockRouter,  # noqa: F811
) -> None:
    rows = [HEADER, _row("Lead", "Alex Example", "Delivery", "")]
    payload, _ = await _sync(router, [_heading("Team"), _heading("Budget"), _table()], rows)
    assert payload["team"] is None


@pytest.mark.req("REQ-057")
async def test_req057_an_excluded_page_has_no_table_read(
    router: respx.MockRouter,  # noqa: F811
) -> None:
    connector, calls = _build_with_rows(router, [_heading("Team"), _table()], [HEADER])
    excluded = page(1, in_db(PROJECTS_DB), PROJECT_PROPS)["id"]

    async def load() -> list[str]:
        return [HR, excluded]

    connector._load_excluded = load
    await collect(connector)
    assert calls == []


@pytest.mark.req("REQ-005")
def test_req005_team_table_edge_cases() -> None:
    assert mapping.team_table([], True) is None
    assert mapping.team_table([HEADER], True) is None  # no data row
    assert mapping.team_table([HEADER, _row("Lead", "A", "B", "")], False) is None
    # Reordered, extra and missing columns; an empty row and a short row.
    rows = [
        _row("Notes", "NAME", " Role ", "Phone"),
        _row("n", "Alex Example", "Lead", "1"),
        _row("", "", "", ""),
        _row("n", "Pat Example"),
    ]
    assert mapping.team_table(rows, True) == [
        {"role": "Lead", "name": "Alex Example", "responsibilities": None},
        {"role": None, "name": "Pat Example", "responsibilities": None},
    ]
    assert mapping.team_table([_row("Phone", "Mail"), _row("1", "2")], True) is None


@pytest.mark.req("REQ-077")
def test_req077_cells_drop_emails_and_control_characters() -> None:
    assert clean_cell("Ask a@example.com now") is None
    assert clean_cell("a\u200b@\u202eexample.com") is None  # a hidden character does not hide it
    assert clean_cell("Lead\u0000\u202e of\n\tteam") == "Lead of team"
    assert clean_cell("   ") is None and clean_cell(None) is None and clean_cell(5) is None
    assert clean_cell(clean_cell("w " * 300)) == clean_cell("w " * 300)
    rows = mapping.team_table(
        [HEADER, _row("pat@example.com", "Alex Example", "Delivery", "")], True
    )
    assert rows == [{"role": None, "name": "Alex Example", "responsibilities": "Delivery"}]


@pytest.mark.req("REQ-077")
def test_req077_clean_team_checks_again_and_limits_rows() -> None:
    many = [{"role": "r", "name": f"n{i}", "responsibilities": None} for i in range(150)]
    assert len(clean_team(many) or []) == MAX_TEAM_ROWS
    mixed = [{"name": "x@example.com"}, "text", {"name": "Alex Example", "email": "e@example.com"}]
    assert clean_team(mixed) == [{"role": None, "name": "Alex Example", "responsibilities": None}]
    assert clean_team("text") is None and clean_team([]) is None and clean_team(None) is None


def _failing(router: respx.MockRouter, status: int) -> TeamOsConnector:  # noqa: F811
    project = page(1, in_db(PROJECTS_DB), PROJECT_PROPS)

    def respond(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/v1/search":
            return httpx.Response(200, json={"results": [project], "has_more": False})
        if TABLE_ID.replace("-", "") in path.replace("-", ""):
            return httpx.Response(status)
        if path.endswith("/children"):
            return httpx.Response(200, json={"results": _blocks(), "has_more": False})
        return httpx.Response(200, json={"parent": {"type": "workspace", "workspace": True}})

    router.route().mock(side_effect=respond)
    client = SourceClient(
        "notion",
        BASE,
        RequestBudget(limit=10_000, window_seconds=60),
        post_allowlist=POST_ALLOWLIST,
    )

    async def load() -> list[str]:
        return [HR]

    return TeamOsConnector(client, load, projects_database_id=PROJECTS_DB)


@pytest.mark.req("REQ-057")
@pytest.mark.parametrize("status", [403, 404])
async def test_req057_an_unreadable_table_gives_null_team_and_the_run_continues(
    router: respx.MockRouter,  # noqa: F811
    status: int,
    capsys: pytest.CaptureFixture[str],
) -> None:
    records = await collect(_failing(router, status))
    assert _project(records)["team"] is None
    assert any(r.entity == "document" for r in records)
    assert "teamos_block_read_denied" in capsys.readouterr().out


@pytest.mark.req("REQ-057")
@pytest.mark.parametrize("status", [401, 500])
async def test_req057_a_401_or_a_server_error_on_the_table_fails_the_run(
    router: respx.MockRouter,  # noqa: F811
    status: int,
) -> None:
    with pytest.raises(httpx.HTTPStatusError):
        await collect(_failing(router, status))


@pytest.mark.req("REQ-009")
async def test_req009_reconcile_reads_no_blocks_and_no_table_rows(
    router: respx.MockRouter,  # noqa: F811
) -> None:
    rows = [HEADER, _row("Lead", "Alex Example", "Delivery", "")]
    connector, calls = _build_with_rows(router, _blocks(), rows)
    ids = await connector.reconcile()
    assert calls == [] and len(ids["project"]) == 1


@pytest.mark.req("REQ-077")
@pytest.mark.parametrize(
    "value",
    [
        "alex @ example.com",
        "alex@ example.com",
        "alex\uff20example.com",
        "alex\ufe6bexample.com",
        "alex@@example.com",
        "alex @@ example.com",
        "ask alex@@example.com",
        "@example.com",
        "alex@",
    ],
)
def test_req077_email_forms_with_spaces_and_other_at_signs_are_dropped(value: str) -> None:
    assert clean_cell(value) is None
    assert clean_cell(f"Ask {value} please") is None


@pytest.mark.req("REQ-077")
def test_req077_a_cell_with_an_at_sign_is_dropped_and_the_other_cells_stay() -> None:
    table = mapping.team_table([HEADER, _row("Lead", "alex@@example.com", "Delivery", "")], True)
    assert table == [{"role": "Lead", "name": None, "responsibilities": "Delivery"}]


def _mention(text: str, kind: str = "user") -> dict[str, Any]:
    user = {"id": "SYN-USER-ID", "person": {"email": "sam@example.com"}}
    return {"plain_text": text, "mention": {"type": kind, kind: user}}


def _cells_row(*cells: list[dict[str, Any]]) -> dict[str, Any]:
    return {"type": "table_row", "table_row": {"cells": list(cells)}}


@pytest.mark.req("REQ-005")
@pytest.mark.req("REQ-077")
def test_req005_a_user_mention_in_the_name_cell_gives_the_display_name_only() -> None:
    plain = [{"plain_text": "Role"}], [{"plain_text": "Name"}], [{"plain_text": "Responsibilities"}]
    rows = [
        _cells_row(*plain),
        _cells_row(
            [{"plain_text": "Lead"}],
            [_mention("@Sam Sample")],
            [{"plain_text": "Owns "}, _mention("@Pat Example")],
        ),
        _cells_row(
            [{"plain_text": "Dev"}],
            [{"plain_text": "with "}, _mention("@Alex Example")],
            [{"plain_text": "Build"}],
        ),
        _cells_row([{"plain_text": "QA"}], [_mention("@x@example.com")], []),
    ]
    team = mapping.team_table(rows, True) or []
    assert [r["name"] for r in team] == ["Sam Sample", "with Alex Example", None]
    # A mention in Responsibilities stays redacted.
    assert team[0]["responsibilities"] == "Owns [mention]"
    assert "SYN-USER-ID" not in repr(team) and "example.com" not in repr(team)
