import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import Response
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine

from admin.credentials_helper import seed_credentials
from admin.test_credentials import API_TOKEN, A, B, _app, _client, _stored
from aiad.admin.connectors import (
    ConfigBody,
    _connector_setup,
    _new_config,
    put_config,
)
from aiad.admin.connectors import test_connector as run_connector_test
from aiad.config import Settings
from aiad.sync.access_check import AccessCheck
from aiad.sync.contract import Connector
from aiad.sync.factories import ConnectorFactory, ConnectorSetup
from aiad.sync.http import RateLimitedError
from sync.fake import FakeConnector

MOCO = "/api/admin/connectors/moco"
JIRA = "/api/admin/connectors/jira"
JOBS = "SELECT tenant_id, lane, kind, dedupe_key FROM app.job WHERE kind = 'sync.reconcile'"
CONFIG = "SELECT enabled, config FROM app.connector WHERE tenant_id = '{t}' AND source = '{s}'"
JIRA_BODY = {
    "baseUrl": "https://acme.atlassian.net",
    "secret": API_TOKEN,
    "account": "svc@example.test",
}
JIRA_URL = JIRA_BODY["baseUrl"]
JIRA_CREDS = {"secret": JIRA_BODY["secret"], "account": JIRA_BODY["account"]}


class _Projects(FakeConnector):
    async def list_projects(self) -> list[tuple[str, str]]:
        return [("AIA", "Synthetic A"), ("TAL", "Excluded"), ("BEE", "Synthetic B")]


@asynccontextmanager
async def _jira_factory(setup: ConnectorSetup) -> AsyncIterator[Connector]:
    yield _Projects("jira")


def _stored_config(url: str, tenant: str, source: str) -> tuple[bool, dict[str, object]]:
    [(enabled, config)] = _stored(url, CONFIG.format(t=tenant, s=source))
    return enabled, config


def _seed_areas(url: str, tenant: str) -> None:
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.connector (tenant_id, source, config) "
                'VALUES (:t, \'moco\', \'{"areas": ["x"], "baseUrl": "https://a.mocoapp.com"}\')'
            ),
            {"t": tenant},
        )
    engine.dispose()


@pytest.mark.integration
@pytest.mark.req("REQ-010")
async def test_req010_tal_in_a_save_request_returns_422_and_stores_nothing(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, A)) as client:
        for projects in (["AIA", "TAL"], ["tal"]):
            response = await client.put(JIRA, json={"projects": projects})
            assert response.status_code == 422
    assert _stored(migrated_url, CONFIG.format(t=A, s="jira")) == []
    assert _stored(migrated_url, JOBS) == []


@pytest.mark.integration
@pytest.mark.req("REQ-010")
async def test_req010_keys_of_another_source_and_bad_values_return_422(
    app_engine: AsyncEngine,
) -> None:
    async with _client(_app(app_engine, A)) as client:
        assert (await client.put(JIRA, json={"clientsDatabaseId": "x"})).status_code == 422
        assert (await client.put(JIRA, json={"projects": ["not a key"]})).status_code == 422
        assert (await client.put(JIRA, json={"projects": None})).status_code == 422
        for field in ("summary,description", "customfield_", "customfield_12345678901"):
            assert (await client.put(JIRA, json={"sprintField": field})).status_code == 422
        assert (
            await client.put(JIRA, json={"baseUrl": "https://x.atlassian.net"})
        ).status_code == 422
        assert (await client.put("/api/admin/connectors/nope", json={})).status_code == 404


@pytest.mark.integration
@pytest.mark.req("REQ-010")
async def test_req010_changed_filters_are_stored_and_queue_one_reconcile(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, A)) as client:
        await seed_credentials(app_engine, A, "jira", JIRA_CREDS, JIRA_URL)
        first = await client.put(JIRA, json={"enabled": True, "projects": ["AIA", "BEE", "AIA"]})
        same = await client.put(JIRA, json={"projects": ["AIA", "BEE"]})
        narrowed = await client.put(JIRA, json={"projects": ["AIA"]})
    assert first.json() == {"reconcileQueued": True}
    assert same.json() == {"reconcileQueued": False}
    assert narrowed.json() == {"reconcileQueued": False}  # the first job is still open
    assert _stored_config(migrated_url, A, "jira") == (
        True,
        {"baseUrl": "https://acme.atlassian.net", "projects": ["AIA"]},
    )
    assert _stored(migrated_url, JOBS) == [(A, "high", "sync.reconcile", "reconcile:jira")]


@pytest.mark.integration
@pytest.mark.req("REQ-010")
async def test_req010_saving_only_the_enable_flag_keeps_the_filters_and_queues_nothing(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, A)) as client:
        await client.put(JIRA, json={"projects": ["AIA"], "sprintField": "customfield_10099"})
        await client.put(JIRA, json={"enabled": True})
        response = await client.put(JIRA, json={"enabled": False})
    assert response.json() == {"reconcileQueued": False}
    assert _stored_config(migrated_url, A, "jira") == (
        False,
        {"projects": ["AIA"], "sprintField": "customfield_10099"},
    )


@pytest.mark.integration
@pytest.mark.req("REQ-010")
@pytest.mark.req("REQ-086")
async def test_req086_moco_update_with_areas_returns_422_and_without_it_keeps_the_stored_value(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _seed_areas(migrated_url, A)
    async with _client(_app(app_engine, A)) as client:
        assert (await client.put(MOCO, json={"areas": ["y"]})).status_code == 422
        assert (await client.put(MOCO, json={"areas": []})).status_code == 422
        assert (await client.put(MOCO, json={"enabled": True})).status_code == 200
    enabled, config = _stored_config(migrated_url, A, "moco")
    assert enabled is True
    assert config == {"areas": ["x"], "baseUrl": "https://a.mocoapp.com"}
    assert _stored(migrated_url, JOBS) == []


@pytest.mark.integration
@pytest.mark.req("REQ-010")
async def test_req010_jira_save_keeps_the_base_url_and_teamos_keys_save_under_notion(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, A)) as client:
        await seed_credentials(app_engine, A, "jira", JIRA_CREDS, JIRA_URL)
        await client.put(JIRA, json={"projects": ["AIA"]})
        teamos = await client.put(
            "/api/admin/connectors/teamos",
            json={
                "projectsDatabaseId": "a" * 32,
                "clientsDatabaseId": "b" * 32,
                "clientProperty": "Kunde",
            },
        )
    assert teamos.status_code == 200
    assert _stored_config(migrated_url, A, "jira")[1] == {
        "baseUrl": "https://acme.atlassian.net",
        "projects": ["AIA"],
    }
    assert _stored_config(migrated_url, A, "notion")[1] == {
        "projectsDatabaseId": "a" * 32,
        "clientsDatabaseId": "b" * 32,
        "clientProperty": "Kunde",
    }


@pytest.mark.integration
@pytest.mark.req("REQ-010")
async def test_req010_a_tenant_saves_only_its_own_config(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, A)) as client:
        await client.put(JIRA, json={"projects": ["AIA"]})
    async with _client(_app(app_engine, B)) as client:
        await client.put(JIRA, json={"projects": ["BEE"]})
    assert _stored_config(migrated_url, A, "jira")[1] == {"projects": ["AIA"]}
    assert _stored_config(migrated_url, B, "jira")[1] == {"projects": ["BEE"]}


@pytest.mark.req("REQ-010")
async def test_req010_only_an_admin_saves_a_config() -> None:
    async with _client(_app(roles=("management",))) as client:
        assert (await client.put(JIRA, json={"enabled": True})).status_code == 403
        assert (await client.get(f"{JIRA}/projects")).status_code == 403


@pytest.mark.integration
@pytest.mark.req("REQ-010")
async def test_req010_project_list_marks_tal_not_selectable_and_shows_the_selection(
    app_engine: AsyncEngine,
) -> None:
    app = _app(app_engine, A, factories={"jira": _jira_factory})
    async with _client(app) as client:
        assert (await client.get(f"{JIRA}/projects")).status_code == 409
        await seed_credentials(app_engine, A, "jira", JIRA_CREDS, JIRA_URL)
        await client.put(JIRA, json={"projects": ["BEE"]})
        response = await client.get(f"{JIRA}/projects")
    assert response.status_code == 200
    assert response.json() == [
        {"key": "AIA", "name": "Synthetic A", "selected": False, "selectable": True},
        {"key": "TAL", "name": "Excluded", "selected": False, "selectable": False},
        {"key": "BEE", "name": "Synthetic B", "selected": True, "selectable": True},
    ]


class _Failing(FakeConnector):
    def __init__(self, error: Exception) -> None:
        super().__init__("jira")
        self._error = error

    async def list_projects(self) -> list[tuple[str, str]]:
        raise self._error


def _failing_factory(error: Exception) -> ConnectorFactory:
    @asynccontextmanager
    async def factory(setup: ConnectorSetup) -> AsyncIterator[Connector]:
        yield _Failing(error)

    return factory


@pytest.mark.integration
@pytest.mark.req("REQ-010")
async def test_req010_project_list_maps_a_rate_limit_to_503_and_hides_a_source_error(
    app_engine: AsyncEngine,
) -> None:
    limited = _app(app_engine, A, factories={"jira": _failing_factory(RateLimitedError())})
    async with _client(limited) as client:
        await seed_credentials(app_engine, A, "jira", JIRA_CREDS, JIRA_URL)
        assert (await client.get(f"{JIRA}/projects")).status_code == 503
    broken = _app(app_engine, A, factories={"jira": _failing_factory(RuntimeError("leak-9f3"))})
    async with _client(broken) as client:
        response = await client.get(f"{JIRA}/projects")
    assert response.status_code == 502
    assert "leak-9f3" not in response.text


@pytest.mark.integration
@pytest.mark.req("REQ-010")
async def test_req010_project_list_answers_409_when_the_stored_jira_config_is_invalid(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    app = _app(app_engine, A, factories={"jira": _jira_factory})
    async with _client(app) as client:
        await seed_credentials(app_engine, A, "jira", JIRA_CREDS, JIRA_URL)
        engine = create_engine(migrated_url)
        with engine.begin() as conn:
            conn.execute(
                text(
                    "UPDATE app.connector SET config = config || '{\"projects\": 5}' "
                    "WHERE source = 'jira'"
                )
            )
        engine.dispose()
        assert (await client.get(f"{JIRA}/projects")).status_code == 409


@pytest.mark.integration
@pytest.mark.req("REQ-010")
async def test_req010_hubspot_can_be_enabled_and_no_reconcile_is_queued_without_credentials(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, A)) as client:
        hubspot = await client.put("/api/admin/connectors/hubspot", json={"enabled": True})
        jira = await client.put(JIRA, json={"projects": ["AIA"]})
    assert hubspot.status_code == 200
    assert jira.json() == {"reconcileQueued": False}
    assert _stored(migrated_url, JOBS) == []


@pytest.mark.integration
@pytest.mark.req("REQ-010")
async def test_req010_the_connector_list_returns_the_saved_filters_but_never_base_url_or_areas(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _seed_areas(migrated_url, A)
    async with _client(_app(app_engine, A)) as client:
        await seed_credentials(app_engine, A, "jira", JIRA_CREDS, JIRA_URL)
        await client.put(JIRA, json={"projects": ["AIA"], "sprintField": "customfield_10099"})
        await client.put(MOCO, json={"enabled": True})
        listed = {c["source"]: c for c in (await client.get("/api/admin/connectors")).json()}
    assert listed["jira"]["filters"] == {"projects": ["AIA"], "sprintField": "customfield_10099"}
    assert listed["moco"]["filters"] == {}


# --- handler paths without a database: the coverage tool does not trace code that runs after an
# awaited database call inside a greenlet, so these keep the changed lines measurable ---


class _Result:
    def __init__(self, value: Any) -> None:
        self._value = value

    def scalar_one_or_none(self) -> Any:
        return self._value

    def first(self) -> Any:
        return self._value


class _Session:
    """Answers the three reads of put_config in order: row, upsert, credentials."""

    def __init__(self, row: Any, credentials: Any) -> None:
        self._results = iter([_Result(row), _Result(None), _Result(credentials)])

    async def execute(self, _stmt: object) -> _Result:
        return next(self._results)


def _put(monkeypatch: pytest.MonkeyPatch, row: Any, credentials: Any, body: dict[str, Any]) -> Any:
    async def fake_enqueue(*_args: Any, **_kwargs: Any) -> bool:
        return True

    async def no_audit(*_args: Any, **_kwargs: Any) -> None:
        return None

    @asynccontextmanager
    async def fake_session(_engine: object, _context: object) -> AsyncIterator[_Session]:
        yield _Session(row, credentials)

    monkeypatch.setattr("aiad.admin.connectors.enqueue", fake_enqueue)
    monkeypatch.setattr("aiad.admin.connectors.record_admin_change", no_audit)
    # The route opens its own session after the checks (no session dependency).
    monkeypatch.setattr("aiad.admin.connectors.tenant_session", fake_session)
    request: Any = SimpleNamespace(
        url=SimpleNamespace(path="/api/admin/connectors/jira"),
        app=SimpleNamespace(state=SimpleNamespace(engine=None)),
    )
    context: Any = SimpleNamespace(tenant_id=A)
    return put_config("jira", ConfigBody(**body), request, context)


@pytest.mark.req("REQ-010")
@pytest.mark.parametrize(
    ("row", "credentials", "body", "status", "queued"),
    [
        (None, ("jira",), {"projects": ["AIA"]}, 200, True),
        (None, None, {"projects": ["AIA"]}, 200, False),
        (
            SimpleNamespace(config={"projects": ["AIA"]}, enabled=True),
            ("jira",),
            {"projects": ["AIA"]},
            200,
            False,
        ),
        (
            SimpleNamespace(config={"projects": 5}, enabled=True),
            ("jira",),
            {"sprintField": "customfield_10020"},
            422,
            False,
        ),
    ],
)
async def test_req010_put_config_queues_only_for_a_change_with_credentials(
    monkeypatch: pytest.MonkeyPatch,
    row: Any,
    credentials: Any,
    body: dict[str, Any],
    status: int,
    queued: bool,
) -> None:
    response = await _put(monkeypatch, row, credentials, body)
    assert response.status_code == status
    if status == 200:
        assert json.loads(response.body) == {"reconcileQueued": queued}


@pytest.mark.req("REQ-010")
async def test_req010_connector_setup_answers_503_without_an_encryption_key() -> None:
    settings = Settings(aiad_env="dev", session_secret=SecretStr("s"))
    request = SimpleNamespace(
        url=SimpleNamespace(path="/x"),
        app=SimpleNamespace(state=SimpleNamespace(settings=settings)),
    )
    response = await _connector_setup(request, SimpleNamespace(tenant_id=A), "jira")  # type: ignore[arg-type]
    assert isinstance(response, Response)
    assert response.status_code == 503


@pytest.mark.integration
@pytest.mark.req("REQ-010")
async def test_req010_teamos_database_id_that_is_not_a_notion_id_returns_422_and_stores_nothing(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    teamos = "/api/admin/connectors/teamos"
    async with _client(_app(app_engine, A)) as client:
        for field in ("projectsDatabaseId", "clientsDatabaseId"):
            for bad in ("<the 32 characters>", "a" * 31, "g" * 32, ""):
                assert (await client.put(teamos, json={field: bad})).status_code == 422
    assert _stored(migrated_url, CONFIG.format(t=A, s="notion")) == []
    assert _stored(migrated_url, JOBS) == []


@pytest.mark.integration
@pytest.mark.req("REQ-010")
async def test_req010_teamos_database_id_with_dashes_or_upper_case_is_accepted_normalized(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    dashed = "ABCDEF01-2345-6789-ABCD-EF0123456789"
    async with _client(_app(app_engine, A)) as client:
        response = await client.put(
            "/api/admin/connectors/teamos", json={"projectsDatabaseId": dashed}
        )
    assert response.status_code == 200
    assert _stored_config(migrated_url, A, "notion")[1] == {
        "projectsDatabaseId": "abcdef0123456789abcdef0123456789"
    }


@pytest.mark.req("REQ-010")
@pytest.mark.parametrize("field", ["projectsDatabaseId", "clientsDatabaseId"])
@pytest.mark.parametrize("bad", ["<the 32 characters>", "a" * 31, "g" * 32, ""])
def test_req010_new_config_rejects_a_database_id_that_is_not_a_notion_id(
    field: str, bad: str
) -> None:
    result = _new_config("notion", ConfigBody(**{field: bad}))
    assert isinstance(result, str)
    assert field in result


@pytest.mark.req("REQ-091")
def test_req091_more_projects_databases_are_normalized_and_stored_once() -> None:
    dashed = "ABCDEF01-2345-6789-ABCD-EF0123456789"
    body = ConfigBody(moreProjectsDatabaseIds=[dashed, "b" * 32, dashed.lower()])
    assert _new_config("notion", body) == {
        "moreProjectsDatabaseIds": ["abcdef0123456789abcdef0123456789", "b" * 32]
    }
    bad = _new_config("notion", ConfigBody(moreProjectsDatabaseIds=["b" * 32, "nope"]))
    assert isinstance(bad, str) and "moreProjectsDatabaseIds" in bad
    with pytest.raises(ValueError, match="at most 64 characters"):
        ConfigBody(moreProjectsDatabaseIds=["b" * 65])
    with pytest.raises(ValueError, match="at most 19"):
        ConfigBody(moreProjectsDatabaseIds=["b" * 32] * 20)


@pytest.mark.integration
@pytest.mark.req("REQ-091")
async def test_req091_a_new_first_database_keeps_the_client_keys_and_the_overview_hides_them(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    teamos = "/api/admin/connectors/teamos"
    first, second, third = "a" * 32, "b" * 32, "c" * 32
    async with _client(_app(app_engine, A)) as client:
        for body in (
            {"projectsDatabaseId": first, "moreProjectsDatabaseIds": [second]},
            {"projectsDatabaseId": second, "moreProjectsDatabaseIds": []},
            {"projectsDatabaseId": third},
        ):
            assert (await client.put(teamos, json=body)).status_code == 200
        # The key is for the server only.
        refused = await client.put(teamos, json={"clientKeyDatabaseId": second})
        assert refused.status_code == 422
        listed = (await client.get("/api/admin/connectors")).json()
    assert _stored_config(migrated_url, A, "notion")[1] == {
        "projectsDatabaseId": third,
        "moreProjectsDatabaseIds": [],
        "clientKeyDatabaseId": first,
    }
    (filters,) = [c["filters"] for c in listed if c["source"] == "teamos"]
    assert filters == {"projectsDatabaseId": third, "moreProjectsDatabaseIds": []}


@pytest.mark.integration
@pytest.mark.req("REQ-091")
@pytest.mark.req("REQ-007")
@pytest.mark.parametrize(
    ("imported", "body", "jobs"),
    [
        (True, {"moreProjectsDatabaseIds": ["b" * 32]}, [("backfill:notion",)]),
        (True, {"projectsDatabaseId": "b" * 32}, [("backfill:notion",)]),
        (True, {"clientProperty": "Kunde"}, []),
        # Step 4 of the dialog queues the first import.
        (False, {"moreProjectsDatabaseIds": ["b" * 32]}, []),
    ],
)
async def test_req091_a_database_added_after_the_first_import_queues_a_full_import(
    app_engine: AsyncEngine,
    migrated_url: str,
    imported: bool,
    body: dict[str, Any],
    jobs: list[tuple[str]],
) -> None:
    engine = create_engine(migrated_url)
    runs = text("DELETE FROM app.sync_run WHERE tenant_id = :t AND source = 'notion'")
    with engine.begin() as conn:
        conn.execute(runs, {"t": A})
        conn.execute(
            text(
                "INSERT INTO app.connector (tenant_id, source, enabled, config)"
                " VALUES (:t, 'notion', true, CAST(:c AS jsonb))"
            ),
            {"t": A, "c": json.dumps({"projectsDatabaseId": "a" * 32})},
        )
        if imported:
            conn.execute(
                text(
                    "INSERT INTO app.sync_run (tenant_id, source, job_type, status, ended_at)"
                    " VALUES (:t, 'notion', 'backfill', 'success', now())"
                ),
                {"t": A},
            )
    try:
        async with _client(_app(app_engine, A)) as client:
            await seed_credentials(app_engine, A, "notion", {"secret": API_TOKEN}, None)
            response = await client.put("/api/admin/connectors/teamos", json=body)
        assert response.json() == {"reconcileQueued": True}
        queued = "SELECT dedupe_key FROM app.job WHERE kind = 'sync.backfill'"
        assert _stored(migrated_url, queued) == jobs
    finally:
        with engine.begin() as conn:
            conn.execute(runs, {"t": A})
        engine.dispose()


@pytest.mark.req("REQ-010")
def test_req010_new_config_normalizes_a_dashed_upper_case_database_id() -> None:
    dashed = "ABCDEF01-2345-6789-ABCD-EF0123456789"
    assert _new_config("notion", ConfigBody(projectsDatabaseId=dashed)) == {
        "projectsDatabaseId": "abcdef0123456789abcdef0123456789"
    }


@pytest.mark.req("REQ-005")
async def test_req005_teamos_test_answers_ok_false_and_names_the_field_for_a_page(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class PageConnector(FakeConnector):
        async def check_access(self) -> AccessCheck:
            return AccessCheck(False, "not_a_database", "the projects database", ("pages",))

    @asynccontextmanager
    async def factory(_setup: ConnectorSetup) -> AsyncIterator[Connector]:
        yield PageConnector("notion")

    async def setup(*_args: Any, **_kwargs: Any) -> Any:
        return factory, None

    monkeypatch.setattr("aiad.admin.connectors._connector_setup", setup)
    request: Any = SimpleNamespace(url=SimpleNamespace(path="/api/admin/connectors/teamos/test"))
    response: Any = await run_connector_test("teamos", request, SimpleNamespace(tenant_id=A))  # type: ignore[arg-type]
    assert json.loads(response.body) == {
        "ok": False,
        "failureClass": "not_a_database",
        "entity": "the projects database",
        "readable": ["pages"],
        "message": "The ID of the projects database is a page, not a database. "
        "Copy the ID of the database and test again.",
    }


JIRA_STORED = {"baseUrl": JIRA_URL}
PAYLOADS = "SELECT payload FROM app.job WHERE kind = 'sync.reconcile'"
AUDIT = (
    "SELECT input_summary FROM app.audit_event WHERE step_type = 'admin_change'"
    " AND tool_name = 'connector.selection_changed'"
)


def _seed_selection(url: str, tenant: str, projects: list[str]) -> None:
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.connector (tenant_id, source, enabled, config)"
                " VALUES (:t, 'jira', true, CAST(:c AS jsonb))"
            ),
            {"t": tenant, "c": json.dumps({"projects": projects})},
        )
    engine.dispose()


async def _save(app_engine: AsyncEngine, migrated_url: str, body: dict[str, Any]) -> None:
    _seed_selection(migrated_url, A, ["AIA", "BEE"])
    async with _client(_app(app_engine, A)) as client:
        await seed_credentials(app_engine, A, "jira", JIRA_CREDS, JIRA_URL)
        response = await client.put(JIRA, json=body)
    assert response.json() == {"reconcileQueued": True}


@pytest.mark.integration
@pytest.mark.req("REQ-009")
@pytest.mark.req("REQ-091")
async def test_req009_req091_a_confirmed_removal_queues_the_reconcile_with_the_deselected_keys(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    await _save(app_engine, migrated_url, {"projects": ["BEE"], "confirmRemoval": True})
    assert _stored(migrated_url, PAYLOADS) == [({"source": "jira", "deselectedProjects": ["AIA"]},)]
    assert _stored(migrated_url, AUDIT) == [("source=jira removal_confirmed=true",)]
    # The flag is a request flag, not a stored filter.
    assert _stored_config(migrated_url, A, "jira")[1] == {**JIRA_STORED, "projects": ["BEE"]}


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_a_removal_without_confirmation_carries_no_deselected_keys(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    await _save(app_engine, migrated_url, {"projects": ["BEE"]})
    assert _stored(migrated_url, PAYLOADS) == [({"source": "jira"},)]
    assert _stored(migrated_url, AUDIT) == [("source=jira",)]


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_confirm_removal_without_a_removed_project_carries_no_deselected_keys(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    await _save(
        app_engine, migrated_url, {"projects": ["AIA", "BEE", "CEE"], "confirmRemoval": True}
    )
    assert _stored(migrated_url, PAYLOADS) == [({"source": "jira"},)]
    assert _stored(migrated_url, AUDIT) == [("source=jira",)]
