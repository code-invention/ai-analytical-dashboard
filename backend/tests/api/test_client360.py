"""GET /api/clients and /api/clients/{id}/360: confirmed links only (REQ-030, REQ-017, REQ-053)."""

import uuid
from collections.abc import AsyncIterator, Iterator
from datetime import UTC, date, datetime
from decimal import Decimal
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import create_async_engine

from aiad.auth.csrf import CSRF_COOKIE, CSRF_HEADER, issue_token
from aiad.auth.session import SESSION_COOKIE, SessionInfo, hash_session_id
from aiad.config import Settings
from aiad.main import create_app
from aiad.tenancy.deps import get_tenant_session
from db.conftest import migrated_url, owner_url  # noqa: F401  (database fixtures)
from isolation.support import role_url

_SECRET = "test-only-session-secret"  # noqa: S105
_TOKEN = issue_token(_SECRET, hash_session_id("synthetic"))
_TENANT = "futurebrains"
_CLIENT = "00000000-0000-0000-0000-0000000000a1"


def _app(roles: tuple[str, ...], **kwargs: Any) -> Any:
    async def lookup(_: bytes) -> SessionInfo:
        return SessionInfo(_TENANT, "u-1", roles)

    settings = Settings(
        aiad_env="dev",
        session_secret=SecretStr(_SECRET),
        entra_redirect_uri="http://test/api/auth/callback",
    )
    return create_app(settings, session_lookup=lookup, **kwargs)


def _http(app: Any) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        cookies={SESSION_COOKIE: "synthetic", CSRF_COOKIE: _TOKEN},
        headers={"Origin": "http://test", CSRF_HEADER: _TOKEN},
    )


class _Rows(list[Any]):
    def first(self) -> Any:
        return self[0] if self else None

    def all(self) -> list[Any]:
        return list(self)

    def one(self) -> Any:
        (row,) = self
        return row


def _stub_client(
    roles: tuple[str, ...], results: dict[str, list[Any]], calls: list[Any] | None = None
) -> httpx.AsyncClient:
    """A stub session: the rows of a statement are picked by the view name in its SQL."""

    async def session() -> AsyncIterator[Any]:
        stub = MagicMock()

        async def execute(statement: Any, params: Any = None) -> _Rows:
            if calls is not None:
                calls.append(params)
            sql = str(statement)
            return _Rows(next((rows for key, rows in results.items() if key in sql), []))

        stub.execute = AsyncMock(side_effect=execute)
        yield stub

    app = _app(roles)
    app.dependency_overrides[get_tenant_session] = session
    return _http(app)


# HubSpot and TeamOS link a client; MOCO, Jira and Asana link a project of the client.
_LEVEL = {
    "hubspot": "client",
    "notion": "client",
    "moco": "project",
    "jira": "project",
    "asana": "project",
}


def _links(*sources: str, level: str | None = None) -> list[Any]:
    return [
        SimpleNamespace(
            entity_type=level or _LEVEL[s],
            source=s,
            source_id=f"{s}-1",
            link_name=f"Synthetic {s}",
        )
        for s in sources
    ]


def _project(name: str, url: str | None, status: str | None) -> SimpleNamespace:
    return SimpleNamespace(
        project_id=uuid.UUID(int=5),
        project_name=name,
        status=status,
        url=url,
        last_edited_at=datetime(2026, 2, 1, tzinfo=UTC) if url else None,
        start_date=date(2026, 1, 15) if url else None,
        links=(
            {
                "prd": "https://example.com/prd",
                "figma": "javascript:alert(1)",
                "x": "https://x.test",
                "board": "https://contoso-my.sharepoint.com/:f:/g/personal/jane/Eabc",
                "sharedFolder": "https://user:x@example.com/",
                "teamsChannel": "https://example.com/a b",
            }
            if url
            else None
        ),
        overview="Line one\x00\n\n\n\nLine two" if url else None,
        success_criteria="- a\n- b" if url else "   ",
        business_value="w " * 1500 if url else None,
        team=(
            [
                {"role": "Lead", "name": "Alex Example", "responsibilities": "Deli\x00very"},
                {"role": "Sponsor", "name": "Pat@example.com", "email": "p@example.com"},
                {"role": None, "name": None, "responsibilities": " "},
            ]
            + [
                {"role": "Dev", "name": f"Dev {i}", "responsibilities": "x" * 300}
                for i in range(150)
            ]
            if url
            else None
        ),
    )


def _person(number: int, name: str, hours: str) -> SimpleNamespace:
    return SimpleNamespace(person_id=uuid.UUID(int=number), person_name=name, hours=Decimal(hours))


_NAME = {"v_entity_name": [SimpleNamespace(name="Synthetic Client")]}


def _link(source: str, source_id: str, level: str) -> SimpleNamespace:
    return SimpleNamespace(entity_type=level, source=source, source_id=source_id, link_name=None)


def _connector(source: str, base_url: str | None) -> SimpleNamespace:
    return SimpleNamespace(source=source, base_url=base_url)


async def _urls(links: list[Any], connectors: list[Any]) -> dict[str, str | None]:
    results = {**_NAME, "v_client_360_link": links, "app.connector": connectors}
    async with _stub_client(("management",), results) as http:
        body = (await http.get(f"/api/clients/{_CLIENT}/360")).json()
    return {f"{x['source']}:{x['sourceId']}": x["url"] for x in body["links"]}


@pytest.mark.req("REQ-030")
async def test_req030_links_carry_source_urls_built_by_the_server() -> None:
    page = "0123456789abcdef0123456789abcdef"
    urls = await _urls(
        [
            _link("moco", "42", "project"),
            _link("jira", "SYN", "project"),
            _link("notion", "01234567-89ab-cdef-0123-456789abcdef", "client"),
            _link("hubspot", "h-1", "client"),
        ],
        [
            _connector("moco", "https://synthetic.mocoapp.com"),
            _connector("jira", "https://synthetic.atlassian.net/"),
        ],
    )

    assert urls == {
        "moco:42": "https://synthetic.mocoapp.com/projects/42",
        "jira:SYN": "https://synthetic.atlassian.net/browse/SYN",
        "teamos:01234567-89ab-cdef-0123-456789abcdef": f"https://www.notion.so/{page}",
        "hubspot:h-1": None,
    }


@pytest.mark.req("REQ-030")
@pytest.mark.parametrize(
    "connectors",
    [
        [],
        [_connector("moco", "http://synthetic.mocoapp.com")],
        [_connector("moco", "https://evil.example")],
        [_connector("moco", None)],
    ],
)
async def test_req030_a_missing_or_invalid_connector_host_gives_a_null_url(
    connectors: list[Any],
) -> None:
    urls = await _urls([_link("moco", "42", "project")], connectors)

    assert urls == {"moco:42": None}


@pytest.mark.req("REQ-030")
async def test_req030_the_source_id_is_one_encoded_path_segment() -> None:
    urls = await _urls(
        [_link("jira", "SYN/1?a#b", "project")],
        [_connector("jira", "https://synthetic.atlassian.net")],
    )

    assert urls == {"jira:SYN/1?a#b": "https://synthetic.atlassian.net/browse/SYN%2F1%3Fa%23b"}


@pytest.mark.req("REQ-030")
async def test_req030_a_malformed_teamos_page_id_gives_a_null_url() -> None:
    urls = await _urls([_link("notion", "not-a-page-id", "client")], [])

    assert urls == {"teamos:not-a-page-id": None}


@pytest.mark.req("REQ-030")
async def test_req030_a_source_without_a_link_returns_no_linked_record() -> None:
    async with _stub_client(("management",), _NAME) as http:
        response = await http.get(f"/api/clients/{_CLIENT}/360")

    body = response.json()
    assert response.status_code == 200
    for section in ("hours", "deals", "delivery", "tasks", "teamos"):
        assert body[section] == {"status": "no_linked_record"}
    assert body["links"] == []


@pytest.mark.req("REQ-030")
async def test_req030_linked_sources_fill_their_sections() -> None:
    deal = SimpleNamespace(
        deal_id=uuid.UUID(int=3),
        deal_name="Deal 1",
        stage="qualified",
        amount=Decimal("1000"),
        currency="EUR",
        close_date=date(2026, 3, 1),
    )
    health = SimpleNamespace(
        project_id=uuid.UUID(int=4),
        project_name="P1",
        as_of_day=date(2026, 2, 20),
        open_issues=3,
        overdue_issues=2,
        overdue_share=Decimal("0.6667"),
        sprint_completion=None,
        open_bugs=1,
    )
    page = _project("Portal", "https://www.notion.so/example-portal", "Active")
    results: dict[str, list[Any]] = {
        **_NAME,
        "v_client_360_link": _links("moco", "hubspot", "jira", "notion"),
        "v_client_360_hours": [_person(1, "Person A", "12.5"), _person(2, "Person B", "7.5")],
        "v_client_360_deal": [deal],
        "v_client_360_delivery": [health],
        "v_client_360_teamos": [page],
    }
    async with _stub_client(("management",), results) as http:
        body = (await http.get(f"/api/clients/{_CLIENT}/360")).json()

    assert body["hours"]["total"] == 20.0
    assert [p["name"] for p in body["hours"]["persons"]] == ["Person A", "Person B"]
    assert body["deals"]["deals"][0]["amount"] == 1000.0
    assert body["delivery"]["projects"][0]["overdueShare"] == 0.6667
    assert body["delivery"]["projects"][0]["sprintCompletion"] is None
    assert body["teamos"]["projects"] == [
        {
            "projectId": str(uuid.UUID(int=5)),
            "name": "Portal",
            "status": "Active",
            "url": "https://www.notion.so/example-portal",
            "lastEditedAt": "2026-02-01T00:00:00+00:00",
            "startDate": "2026-01-15",
            "links": {"prd": "https://example.com/prd"},
            "overview": "Line one\n\nLine two",
            "successCriteria": "- a\n- b",
            "businessValue": body["teamos"]["projects"][0]["businessValue"],
            "team": body["teamos"]["projects"][0]["team"],
        }
    ]
    # The API cuts again, whatever the store holds (REQ-077).
    assert len(body["teamos"]["projects"][0]["businessValue"]) <= 2000
    # The team table is cleaned again: no email, no empty row, at most 100 rows of 200 characters.
    team = body["teamos"]["projects"][0]["team"]
    assert team[0] == {"role": "Lead", "name": "Alex Example", "responsibilities": "Delivery"}
    assert team[1] == {"role": "Sponsor", "name": None, "responsibilities": None}
    assert len(team) == 100 and len(team[2]["responsibilities"]) == 200
    assert "example.com" not in str(team)
    assert {link["source"] for link in body["links"]} == {"moco", "hubspot", "jira", "teamos"}


@pytest.mark.req("REQ-030")
@pytest.mark.req("REQ-098")
async def test_req030_a_linked_asana_project_fills_the_tasks_section_with_counts() -> None:
    project = SimpleNamespace(
        project_id=uuid.UUID(int=7),
        project_name="Asana Alpha",
        open_tasks=3,
        overdue_tasks=1,
        completed_tasks=5,
    )
    # The totals come from their own statement, the only one that reads curated.v_work_item.
    results = {
        **_NAME,
        "v_client_360_link": _links("asana"),
        "v_work_item": [SimpleNamespace(open_tasks=2, overdue_tasks=0)],
        "v_client_360_tasks": [project],
    }
    async with _stub_client(("management",), results) as http:
        body = (await http.get(f"/api/clients/{_CLIENT}/360")).json()

    assert body["tasks"] == {
        "status": "ok",
        "totals": {"openTasks": 2, "overdueTasks": 0},
        "projects": [
            {
                "projectId": str(uuid.UUID(int=7)),
                "name": "Asana Alpha",
                "openTasks": 3,
                "overdueTasks": 1,
                "completedTasks": 5,
            }
        ],
    }
    # The Asana link has no web address: AIAD builds none for Asana.
    assert body["links"] == [
        {"source": "asana", "sourceId": "asana-1", "name": "Synthetic asana", "url": None}
    ]


@pytest.mark.req("REQ-030")
async def test_req030_a_client_level_asana_link_does_not_fill_the_tasks_section() -> None:
    results = {**_NAME, "v_client_360_link": _links("asana", level="client")}
    async with _stub_client(("management",), results) as http:
        body = (await http.get(f"/api/clients/{_CLIENT}/360")).json()

    assert body["tasks"] == {"status": "no_linked_record"}


@pytest.mark.req("REQ-030")
async def test_req030_a_linked_source_without_rows_is_ok_not_unlinked() -> None:
    results = {**_NAME, "v_client_360_link": _links("hubspot")}
    async with _stub_client(("management",), results) as http:
        body = (await http.get(f"/api/clients/{_CLIENT}/360")).json()

    assert body["deals"] == {"status": "ok", "deals": []}
    assert body["hours"] == {"status": "no_linked_record"}
    assert body["delivery"] == {"status": "no_linked_record"}


@pytest.mark.req("REQ-030")
async def test_req030_a_project_level_teamos_link_does_not_fill_the_teamos_section() -> None:
    page = _project("Portal", None, None)
    results = {
        **_NAME,
        "v_client_360_link": _links("notion", level="project"),
        "v_client_360_teamos": [page],
    }
    async with _stub_client(("management",), results) as http:
        body = (await http.get(f"/api/clients/{_CLIENT}/360")).json()

    assert body["teamos"] == {"status": "no_linked_record"}


@pytest.mark.req("REQ-030")
async def test_req030_a_client_level_moco_link_does_not_fill_the_hours_section() -> None:
    results = {
        **_NAME,
        "v_client_360_link": _links("moco", level="client"),
        "v_client_360_hours": [_person(1, "Person A", "12.5")],
    }
    async with _stub_client(("management",), results) as http:
        body = (await http.get(f"/api/clients/{_CLIENT}/360")).json()

    assert body["hours"] == {"status": "no_linked_record"}


@pytest.mark.req("REQ-030")
async def test_req030_an_unknown_client_gets_404() -> None:
    async with _stub_client(("management",), {}) as http:
        assert (await http.get(f"/api/clients/{_CLIENT}/360")).status_code == 404


@pytest.mark.req("REQ-030")
async def test_req030_a_reversed_date_range_gets_422() -> None:
    async with _stub_client(("management",), {}) as http:
        url = f"/api/clients/{_CLIENT}/360?from=2026-03-01&to=2026-02-01"
        assert (await http.get(url)).status_code == 422


@pytest.mark.req("REQ-053")
@pytest.mark.parametrize("path", ["/api/clients", f"/api/clients/{_CLIENT}/360"])
async def test_req053_an_admin_without_management_gets_403(path: str) -> None:
    async with _stub_client(("admin",), {}) as http:
        assert (await http.get(path)).status_code == 403


@pytest.mark.req("REQ-030")
async def test_req030_the_client_list_escapes_wildcards_in_the_search() -> None:
    calls: list[Any] = []
    results = {"v_entity_name": [SimpleNamespace(id=uuid.UUID(int=1), name="Synthetic 100%")]}
    async with _stub_client(("management",), results, calls) as http:
        response = await http.get("/api/clients", params={"q": "100%_"})

    assert response.json() == [{"id": str(uuid.UUID(int=1)), "name": "Synthetic 100%"}]
    assert calls == [{"q": "100!%!_"}]


# Integration: real views, synthetic rows. C1 has every link plus two unconfirmed suggestions;
# C2 has no link; another tenant has a client of its own.
_OTHER = "ew-tec"
_IDS = {
    "C1": _CLIENT, "C2": "00000000-0000-0000-0000-0000000000a2",
    "AP": "00000000-0000-0000-0000-0000000000b1", "MP": "00000000-0000-0000-0000-0000000000b2",
    "JP": "00000000-0000-0000-0000-0000000000b3", "MP2": "00000000-0000-0000-0000-0000000000b4",
    "CO": "00000000-0000-0000-0000-0000000000c1", "CO2": "00000000-0000-0000-0000-0000000000c2",
    "TC": "00000000-0000-0000-0000-0000000000c3", "PA": "00000000-0000-0000-0000-000000000101",
    "PB": "00000000-0000-0000-0000-000000000102", "OC": "00000000-0000-0000-0000-0000000000d1",
    "OAP": "00000000-0000-0000-0000-0000000000d2", "OMP": "00000000-0000-0000-0000-0000000000d3",
    "OP": "00000000-0000-0000-0000-0000000000d4",
    "TC2": "00000000-0000-0000-0000-0000000000c4", "TC3": "00000000-0000-0000-0000-0000000000c5",
    "TP1": "00000000-0000-0000-0000-000000000201", "TP2": "00000000-0000-0000-0000-000000000202",
    "TP3": "00000000-0000-0000-0000-000000000203", "OTC": "00000000-0000-0000-0000-0000000000d5",
    "OTP": "00000000-0000-0000-0000-0000000000d6",
    "AS1": "00000000-0000-0000-0000-0000000000b5", "AS2": "00000000-0000-0000-0000-0000000000b6",
    "AP2": "00000000-0000-0000-0000-0000000000b7", "OAS": "00000000-0000-0000-0000-0000000000d7",
    "AS3": "00000000-0000-0000-0000-0000000000b8",
}  # fmt: skip
_SEED = """
INSERT INTO core.client (id, tenant_id, source, source_id, name) VALUES
  ('{C1}', :t, 'aiad', 'c1', 'Synthetic One'), ('{C2}', :t, 'aiad', 'c2', 'Synthetic Two'),
  ('{TC}', :t, 'notion', 'tc1', 'Synthetic TeamOS'),
  ('{TC2}', :t, 'notion', 'tc2', 'Other TeamOS Client'),
  ('{TC3}', :t, 'notion', 'tc3', 'Empty TeamOS Client');
INSERT INTO core.project (id, tenant_id, source, source_id, client_id, name) VALUES
  ('{AP}', :t, 'aiad', 'ap1', '{C1}', 'AIAD Project'), ('{MP}', :t, 'moco', 'mp1', NULL, 'MOCO 1'),
  ('{MP2}', :t, 'moco', 'mp2', NULL, 'MOCO 2'), ('{JP}', :t, 'jira', 'jp1', NULL, 'Jira 1'),
  ('{TP1}', :t, 'notion', 'tp1', '{TC}', 'Portal'),
  ('{TP2}', :t, 'notion', 'tp2', '{TC}', 'Mobile App'),
  ('{TP3}', :t, 'notion', 'tp3', '{TC2}', 'Project of another client');
UPDATE core.project SET start_date = '2026-01-15',
  links = '{{"prd": "https://example.com/prd", "figma": "ftp://x"}}'::jsonb,
  overview = 'Synthetic overview', success_criteria = E'- one\n- two' WHERE id = '{TP1}';
INSERT INTO core.person (id, tenant_id, name) VALUES
  ('{PA}', :t, 'Person A'), ('{PB}', :t, 'Person B');
INSERT INTO core.time_entry (tenant_id, source, source_id, person_id, project_id, entry_date,
  hours, billable) VALUES
  (:t, 'moco', 't1', '{PA}', '{MP}', '2026-01-10', 4, true),
  (:t, 'moco', 't2', '{PA}', '{MP}', '2026-02-10', 3, true),
  (:t, 'moco', 't3', '{PB}', '{MP}', '2026-02-11', 2, true),
  (:t, 'moco', 't4', '{PB}', '{MP2}', '2026-02-11', 99, true);
INSERT INTO core.company (id, tenant_id, source, source_id, name) VALUES
  ('{CO}', :t, 'hubspot', 'co1', 'Synthetic Company'),
  ('{CO2}', :t, 'hubspot', 'co2', 'Unconfirmed Company');
INSERT INTO core.deal (tenant_id, source, source_id, company_id, name, stage, status, amount)
  VALUES
  (:t, 'hubspot', 'd1', '{CO}', 'Open Deal', 'qualified', NULL, 1000),
  (:t, 'hubspot', 'd2', '{CO}', 'Won Deal', 'closedwon', NULL, 2000),
  (:t, 'hubspot', 'd3', '{CO2}', 'Unconfirmed Deal', 'qualified', NULL, 500),
  (:t, 'hubspot', 'd4', '{CO}', 'Open Deal B', '4711', NULL, 300);
UPDATE core.deal SET stage_label = 'Qualified to buy' WHERE source_id = 'd1';
INSERT INTO core.project (id, tenant_id, source, source_id, client_id, name) VALUES
  ('{AP2}', :t, 'aiad', 'ap2', '{C1}', 'Second AIAD Project'),
  ('{AS1}', :t, 'asana', 'as1', NULL, 'Asana Alpha'),
  ('{AS2}', :t, 'asana', 'as2', NULL, 'Asana Unlinked'),
  ('{AS3}', :t, 'asana', 'as3', NULL, 'Asana Beta');
INSERT INTO core.work_item (tenant_id, source, source_id, completed, due_date) VALUES
  (:t, 'asana', 'w1', false, current_date - 3), (:t, 'asana', 'w2', false, NULL),
  (:t, 'asana', 'w3', true, current_date - 9), (:t, 'asana', 'w4', false, NULL),
  (:t, 'asana', 'w5', false, NULL);
INSERT INTO core.work_item_project (tenant_id, work_item_id, project_id)
  SELECT w.tenant_id, w.id, CASE w.source_id WHEN 'w4' THEN '{AS2}' WHEN 'w5' THEN '{AS3}'
    ELSE '{AS1}' END::uuid
  FROM core.work_item w WHERE w.tenant_id = :t;
INSERT INTO core.work_item_project (tenant_id, work_item_id, project_id)
  SELECT w.tenant_id, w.id, '{AS3}' FROM core.work_item w
  WHERE w.tenant_id = :t AND w.source_id = 'w1';
INSERT INTO core.document (tenant_id, source, source_id, title, url, project_id,
  last_edited_at) VALUES
  (:t, 'notion', 'pg1', 'Portal page', 'https://www.notion.so/example-portal', '{TP1}',
   '2026-02-01T00:00:00Z'),
  (:t, 'notion', 'pg3', 'Other page', 'https://www.notion.so/example-other', '{TP3}',
   '2026-03-01T00:00:00Z');
INSERT INTO curated.agg_issue_daily (tenant_id, day, project_id, open_issues, overdue_issues,
  open_bugs, open_bug_age_days_sum) VALUES (:t, '2026-02-20', '{JP}', 4, 1, 0, 0);
INSERT INTO core.source_ref (tenant_id, source, source_id, entity_type, entity_id) VALUES
  (:t, 'moco', 'mp1', 'project', '{AP}'), (:t, 'jira', 'jp1', 'project', '{AP}'),
  (:t, 'asana', 'as1', 'project', '{AP}'), (:t, 'asana', 'as1', 'project', '{AP2}'),
  (:t, 'asana', 'as3', 'project', '{AP2}'),
  (:t, 'hubspot', 'co1', 'client', '{C1}'), (:t, 'notion', 'tc1', 'client', '{C1}');
INSERT INTO core.link_suggestion (tenant_id, source, source_id, entity_type, entity_id,
  confidence, reason) VALUES
  (:t, 'hubspot', 'co2', 'client', '{C1}', 0.9, 'synthetic'),
  (:t, 'moco', 'mp2', 'project', '{AP}', 0.9, 'synthetic'),
  (:t, 'asana', 'as2', 'project', '{AP}', 0.9, 'synthetic')
"""
_SEED_OTHER = """
INSERT INTO core.client (id, tenant_id, source, source_id, name) VALUES
  ('{OC}', :o, 'aiad', 'oc1', 'Other Tenant Client'),
  ('{OTC}', :o, 'notion', 'tc1', 'Other Tenant TeamOS');
INSERT INTO core.project (id, tenant_id, source, source_id, client_id, name) VALUES
  ('{OAP}', :o, 'aiad', 'oap1', '{OC}', 'Other AIAD Project'),
  ('{OTP}', :o, 'notion', 'tp1', '{OTC}', 'Other Tenant Portal'),
  ('{OMP}', :o, 'moco', 'mp1', NULL, 'Other MOCO'),
  ('{OAS}', :o, 'asana', 'as1', NULL, 'Other Asana');
INSERT INTO core.work_item (tenant_id, source, source_id) VALUES (:o, 'asana', 'w1');
INSERT INTO core.work_item_project (tenant_id, work_item_id, project_id)
  SELECT w.tenant_id, w.id, '{OAS}' FROM core.work_item w WHERE w.tenant_id = :o;
INSERT INTO core.person (id, tenant_id, name) VALUES ('{OP}', :o, 'Other Person');
INSERT INTO core.time_entry (tenant_id, source, source_id, person_id, project_id, entry_date,
  hours, billable) VALUES (:o, 'moco', 'ot1', '{OP}', '{OMP}', '2026-02-10', 1000, true);
INSERT INTO core.source_ref (tenant_id, source, source_id, entity_type, entity_id) VALUES
  (:o, 'moco', 'mp1', 'project', '{OAP}'), (:o, 'hubspot', 'co1', 'client', '{OC}'),
  (:o, 'asana', 'as1', 'project', '{OAP}'), (:o, 'notion', 'tc1', 'client', '{OC}')
"""
_CLEAN = (
    "core.source_ref", "core.link_suggestion", "curated.agg_issue_daily", "core.document",
    "core.deal", "core.company", "core.time_entry", "core.person", "core.work_item_project",
    "core.work_item", "core.project", "core.client",
)  # fmt: skip


def _fill(sql: str) -> list[str]:
    return [s for s in sql.format(**_IDS).split(";") if s.strip()]


@pytest.fixture
def seeded(migrated_url: str) -> Iterator[str]:  # noqa: F811
    engine = create_engine(migrated_url)

    def clean() -> None:
        with engine.begin() as conn:
            for table in _CLEAN:
                conn.execute(text(f"DELETE FROM {table}"))  # noqa: S608

    clean()
    with engine.begin() as conn:
        for statement in _fill(_SEED):
            conn.execute(text(statement), {"t": _TENANT})
        for statement in _fill(_SEED_OTHER):
            conn.execute(text(statement), {"o": _OTHER})
    yield migrated_url
    clean()
    engine.dispose()


@pytest.fixture
async def live(seeded: str) -> AsyncIterator[httpx.AsyncClient]:
    engine = create_async_engine(role_url(seeded, "aiad_app", "AIAD_APP_DB_PASSWORD"))
    async with _http(_app(("management",), engine=engine)) as http:
        yield http
    await engine.dispose()


@pytest.mark.integration
@pytest.mark.req("REQ-030")
@pytest.mark.req("REQ-017")
async def test_req030_req017_the_views_return_confirmed_links_only(
    live: httpx.AsyncClient,
) -> None:
    body = (await live.get(f"/api/clients/{_IDS['C1']}/360")).json()

    assert body["hours"]["total"] == 9.0
    assert {(p["name"], p["hours"]) for p in body["hours"]["persons"]} == {
        ("Person A", 7.0),
        ("Person B", 2.0),
    }
    # A deal shows the name of its stage, and the stage ID when no name is stored (AIAD-536).
    assert [(d["name"], d["stage"]) for d in body["deals"]["deals"]] == [
        ("Open Deal", "Qualified to buy"),
        ("Open Deal B", "4711"),
    ]
    assert body["delivery"]["projects"][0]["openIssues"] == 4
    assert {link["source"] for link in body["links"]} == {
        "moco",
        "jira",
        "hubspot",
        "teamos",
        "asana",
    }


@pytest.mark.integration
@pytest.mark.req("REQ-030")
@pytest.mark.req("REQ-098")
async def test_req030_the_tasks_of_a_linked_asana_project_show_as_counts(
    live: httpx.AsyncClient,
) -> None:
    body = (await live.get(f"/api/clients/{_IDS['C1']}/360")).json()
    without = (await live.get(f"/api/clients/{_IDS['C2']}/360")).json()

    # Asana Alpha links to two projects of the client and is one row. The project with a link
    # suggestion only does not show, and neither does the project of another tenant.
    assert body["tasks"]["projects"] == [
        {
            "projectId": _IDS["AS1"],
            "name": "Asana Alpha",
            "openTasks": 2,
            "overdueTasks": 1,
            "completedTasks": 1,
        },
        {
            "projectId": _IDS["AS3"],
            "name": "Asana Beta",
            "openTasks": 2,
            "overdueTasks": 1,
            "completedTasks": 0,
        },
    ]
    assert without["tasks"] == {"status": "no_linked_record"}


@pytest.mark.integration
@pytest.mark.req("REQ-030")
@pytest.mark.req("REQ-098")
async def test_req030_the_task_totals_count_a_task_of_two_linked_projects_once(
    live: httpx.AsyncClient,
) -> None:
    tasks = (await live.get(f"/api/clients/{_IDS['C1']}/360")).json()["tasks"]

    # One open, overdue task is in Asana Alpha and in Asana Beta: each project row counts it.
    assert sum(p["openTasks"] for p in tasks["projects"]) == 4
    assert sum(p["overdueTasks"] for p in tasks["projects"]) == 2
    assert tasks["totals"] == {"openTasks": 3, "overdueTasks": 1}


@pytest.mark.integration
@pytest.mark.req("REQ-030")
async def test_req030_linked_asana_projects_without_tasks_give_totals_of_zero(
    seeded: str, live: httpx.AsyncClient
) -> None:
    engine = create_engine(seeded)
    with engine.begin() as conn:
        conn.execute(
            text("DELETE FROM core.work_item_project WHERE tenant_id = :t"), {"t": _TENANT}
        )
    engine.dispose()

    tasks = (await live.get(f"/api/clients/{_IDS['C1']}/360")).json()["tasks"]

    assert tasks["totals"] == {"openTasks": 0, "overdueTasks": 0}
    assert [p["openTasks"] for p in tasks["projects"]] == [0, 0]


@pytest.mark.integration
@pytest.mark.req("REQ-030")
async def test_req030_the_teamos_card_lists_every_project_of_the_client(
    live: httpx.AsyncClient,
) -> None:
    body = (await live.get(f"/api/clients/{_IDS['C1']}/360")).json()

    # Portal has a stored page (URL and date); Mobile App has none, so no link. The project of
    # another TeamOS client and the project of another tenant do not show.
    projects = body["teamos"]["projects"]
    assert [(p["name"], p["url"], p["lastEditedAt"] is None) for p in projects] == [
        ("Portal", "https://www.notion.so/example-portal", False),
        ("Mobile App", None, True),
    ]


@pytest.mark.integration
@pytest.mark.req("REQ-030")
async def test_req030_a_linked_teamos_client_without_projects_gives_an_empty_list(
    seeded: str, live: httpx.AsyncClient
) -> None:
    engine = create_engine(seeded)
    with engine.begin() as conn:
        conn.execute(
            text("DELETE FROM core.source_ref WHERE source = 'notion' AND tenant_id = :t"),
            {"t": _TENANT},
        )
        conn.execute(
            text(
                "INSERT INTO core.source_ref (tenant_id, source, source_id, entity_type, entity_id)"
                " VALUES (:t, 'notion', 'tc3', 'client', :c)"
            ),
            {"t": _TENANT, "c": _IDS["C1"]},
        )
    engine.dispose()

    body = (await live.get(f"/api/clients/{_IDS['C1']}/360")).json()

    assert body["teamos"] == {"status": "ok", "projects": []}


@pytest.mark.integration
@pytest.mark.req("REQ-030")
async def test_req030_the_hours_follow_the_date_range(live: httpx.AsyncClient) -> None:
    url = f"/api/clients/{_IDS['C1']}/360?from=2026-02-01&to=2026-02-28"
    body = (await live.get(url)).json()

    assert body["hours"]["total"] == 5.0


@pytest.mark.integration
@pytest.mark.req("REQ-030")
async def test_req030_a_client_without_links_says_no_linked_record(
    live: httpx.AsyncClient,
) -> None:
    body = (await live.get(f"/api/clients/{_IDS['C2']}/360")).json()

    assert body["deals"] == {"status": "no_linked_record"}
    assert body["hours"] == {"status": "no_linked_record"}


@pytest.mark.integration
@pytest.mark.req("REQ-030")
async def test_req030_the_list_and_360_hide_other_tenants(live: httpx.AsyncClient) -> None:
    clients = (await live.get("/api/clients")).json()
    other = await live.get(f"/api/clients/{_IDS['OC']}/360")

    assert [c["name"] for c in clients] == ["Synthetic One", "Synthetic Two"]
    assert other.status_code == 404


_VIEWS = (
    "v_client_360_link",
    "v_client_360_hours",
    "v_client_360_deal",
    "v_client_360_delivery",
    "v_client_360_tasks",
    "v_client_360_teamos",
)


def _count_rows(url: str, roles: str, where: str) -> dict[str, int]:
    engine = create_engine(role_url(url, "aiad_app", "AIAD_APP_DB_PASSWORD"))
    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "SELECT set_config('app.tenant_id', :t, true),"
                    " set_config('app.roles', :r, true)"
                ),
                {"t": _TENANT, "r": roles},
            )
            return {
                v: conn.execute(
                    text(f"SELECT count(*) FROM curated.{v} {where}")  # noqa: S608
                ).scalar_one()
                for v in _VIEWS
            }
    finally:
        engine.dispose()


@pytest.mark.integration
@pytest.mark.req("REQ-067")
def test_req067_the_app_role_and_the_chat_role_can_read_the_tasks_view(
    migrated_url: str,  # noqa: F811
) -> None:
    engine = create_engine(migrated_url)
    try:
        with engine.connect() as conn:
            granted = {
                role: conn.execute(
                    text("SELECT has_table_privilege(:r, 'curated.v_client_360_tasks', 'SELECT')"),
                    {"r": role},
                ).scalar_one()
                for role in ("aiad_app", "aiad_ai")
            }
    finally:
        engine.dispose()

    assert granted == {"aiad_app": True, "aiad_ai": True}


@pytest.mark.integration
@pytest.mark.req("REQ-053")
def test_req053_an_admin_only_context_sees_no_row_of_any_client_360_view(seeded: str) -> None:
    assert _count_rows(seeded, "admin", "") == dict.fromkeys(_VIEWS, 0)


@pytest.mark.integration
@pytest.mark.req("REQ-053")
def test_req053_the_views_show_nothing_of_another_tenant(seeded: str) -> None:
    where = f"WHERE client_id = '{_IDS['OC']}'"
    assert _count_rows(seeded, "management", where) == dict.fromkeys(_VIEWS, 0)
    assert _count_rows(seeded, "management", "")["v_client_360_link"] > 0


@pytest.mark.integration
@pytest.mark.req("REQ-030")
async def test_req030_the_start_date_and_only_http_links_show_per_project(
    live: httpx.AsyncClient,
) -> None:
    body = (await live.get(f"/api/clients/{_IDS['C1']}/360")).json()

    by_name = {p["name"]: p for p in body["teamos"]["projects"]}
    assert by_name["Portal"]["startDate"] == "2026-01-15"
    assert by_name["Portal"]["links"] == {"prd": "https://example.com/prd"}
    assert (by_name["Mobile App"]["startDate"], by_name["Mobile App"]["links"]) == (None, {})
    assert by_name["Portal"]["overview"] == "Synthetic overview"
    assert by_name["Portal"]["successCriteria"] == "- one\n- two"
    assert by_name["Portal"]["businessValue"] is None
    assert by_name["Mobile App"]["overview"] is None
