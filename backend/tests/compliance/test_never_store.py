"""Never-store scan after a full synthetic sync of all five connectors (REQ-077, REQ-070).

Every source answers with payloads that carry the never-store values. After the real backfill
run (connector, `write_raw`, mapping hooks) the scan looks for those values in `raw`, `core`
(with the search index `core.document_chunk`) and `curated`, and in the captured logs.
"""

import base64
import json
import re
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
import respx
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine

from ai_provider.test_contract import BASE, _chat_body, _settings  # noqa: PLC2701
from aiad.ai_provider import ModelProviderError, build_provider
from aiad.connectors.hubspot.connector import POST_ALLOWLIST as HUBSPOT_POSTS
from aiad.connectors.hubspot.connector import HubSpotConnector
from aiad.connectors.moco.areas import DEFAULT_ENTITIES
from aiad.logging import configure_logging
from aiad.sync.backfill import run_backfill
from aiad.sync.budget import RequestBudget
from aiad.sync.contract import Connector
from aiad.sync.factories import (
    ConnectorSetup,
    asana_factory,
    jira_factory,
    moco_factory,
    notion_factory,
)
from aiad.sync.http import SourceClient
from connectors.hubspot.test_hubspot import respond as hubspot_respond
from connectors.jira.test_jira import issue as jira_issue
from connectors.jira.test_jira import make_responder as jira_responder
from connectors.moco.conftest import NEVER_STORE as MOCO_NEVER_STORE
from connectors.moco.conftest import respond as moco_respond
from connectors.teamos.test_teamos import (
    CLIENT_PROPS,
    CLIENTS_DB,
    HR,
    HR_PLAIN,
    PROJECT_PROPS,
    PROJECTS_DB,
    in_db,
    page,
    uid,
)
from connectors.teamos.test_teamos import make_responder as teamos_responder
from sync.recorder import CallRecorder

TENANT = "eval"  # the synthetic tenant; the fixtures purge its rows before and after
HOSTS = {
    "moco": "acme.mocoapp.com",
    "jira": "synthetic.atlassian.net",
    "notion": "api.notion.com",
    "hubspot": "api.hubapi.com",
    "asana": "app.asana.com",
}
SECRETS = {name: f"SYN-SECRET-{name}-186" for name in HOSTS}
JIRA_ACCOUNT = "syn-account-186"
JIRA_BASIC = base64.b64encode(f"{JIRA_ACCOUNT}:{SECRETS['jira']}".encode()).decode()
OPENAI_KEY = "SYN-OPENAI-KEY-186"
QUESTION = "SYN-QUESTION-186 how many hours did the team book?"

JIRA_VALUES = ("SYN-WORKLOG-186", "SYN-COMMENT-186", "SYN-TAL-186", "TAL-3")
# HubSpot: contact details, notes and mails that the payloads carry but the connector never maps.
HUBSPOT_VALUES = ("contact@example.test", "+00 111", "private note", "private subject", "+00 000")
TEAM_EMAIL = "alex.contact@example.com"
TEAM_WRONG_CELL = "pat.pasted@example.com"
TEAMOS_VALUES = (
    "SYN-NOTES-186", "SYN-NOTION-PERSON-186", "SYN-HR-186", HR_PLAIN, TEAM_EMAIL, TEAM_WRONG_CELL,
    "SYN-NOTION-USER-399", "sam.mention@example.com",
)  # fmt: skip
# Asana: the task name, the notes, the comments, the custom fields and each detail of a person.
ASANA_PROJECT, ASANA_OTHER_PROJECT = "515001", "515002"
# The ID of the project that is not selected is digits only, so the scan cannot look for it: a
# hash or a time can hold the same digits. The control of the scan test checks the stored list.
ASANA_VALUES = (
    "SYN-ASANA-TASK-NAME-515", "SYN-ASANA-NOTES-515", "SYN-ASANA-CUSTOM-515",
    "SYN-ASANA-PERSON-515", "asana.person@example.test", "SYN-ASANA-OTHER-SECTION-515",
    "SYN-ASANA-SECTION-515", "SYN-ASANA-PROJECT-NAME-515", "SYN-ASANA-USER-ID-515",
)  # fmt: skip
NEVER_STORE = (
    *MOCO_NEVER_STORE, *JIRA_VALUES, *HUBSPOT_VALUES, *TEAMOS_VALUES, *ASANA_VALUES,
)  # fmt: skip
CREDENTIALS = (*SECRETS.values(), JIRA_BASIC, OPENAI_KEY)

PURGED_APP = ("job", "sync_run", "sync_cursor", "outbox_event", "source_budget", "connector")
SCANNED_SCHEMAS = ("raw", "core", "curated")
TENANT_TABLES = (
    "SELECT table_schema, table_name FROM information_schema.columns"
    " WHERE column_name = 'tenant_id' AND table_schema = ANY(:s)"
)


def _purge(url: str) -> None:
    """Delete the tenant's rows; foreign keys decide the order, so retry what was refused."""
    engine = create_engine(url)
    with engine.connect() as conn:
        found = conn.execute(text(TENANT_TABLES), {"s": ["raw", "core"]}).all()
        views = set(
            conn.execute(
                text("SELECT table_schema || '.' || table_name FROM information_schema.views")
            ).scalars()
        )
        tables = [f"{s}.{t}" for s, t in found if f"{s}.{t}" not in views]
        tables += [f"app.{name}" for name in PURGED_APP]
        while tables:
            refused = []
            for table in tables:
                try:
                    with conn.begin_nested():
                        conn.execute(
                            text(f"DELETE FROM {table} WHERE tenant_id = :t"),  # noqa: S608
                            {"t": TENANT},
                        )
                except IntegrityError:
                    refused.append(table)
            if len(refused) == len(tables):
                raise RuntimeError(f"cannot purge {refused}")
            tables = refused
        conn.commit()
    engine.dispose()


@pytest.fixture
def clean_tenant(migrated_url: str) -> Iterator[None]:
    _purge(migrated_url)
    yield
    _purge(migrated_url)


def _dump(url: str) -> dict[str, str]:
    """Text of every row of the tenant, per table or view, in the scanned schemas."""
    engine = create_engine(url)
    dumped: dict[str, str] = {}
    with engine.connect() as conn:
        for schema, name in conn.execute(text(TENANT_TABLES), {"s": list(SCANNED_SCHEMAS)}):
            rows = conn.execute(
                text(f"SELECT row_to_json(t)::text FROM {schema}.{name} t WHERE tenant_id = :t"),  # noqa: S608
                {"t": TENANT},
            ).scalars()
            dumped[f"{schema}.{name}"] = "\n".join(rows)
    engine.dispose()
    return dumped


def _scan(dumped: dict[str, str]) -> list[tuple[str, str]]:
    return [(table, v) for table, body in dumped.items() for v in NEVER_STORE if v in body]


def _jira_data() -> dict[str, list[dict[str, Any]]]:
    kept = jira_issue(2, "ABC")
    kept["fields"]["worklog"]["worklogs"][0]["comment"] = "SYN-WORKLOG-186"
    kept["fields"]["comment"]["comments"][0]["body"] = "SYN-COMMENT-186"
    tal = jira_issue(3, "TAL")
    tal["fields"]["summary"] = "SYN-TAL-186"
    # The TAL issue sits in the ABC answer: the connector must drop it a second time.
    return {"ABC": [kept, tal]}


def _teamos_pages() -> list[dict[str, Any]]:
    project = {
        **PROJECT_PROPS,
        "Team": {"type": "people", "people": [{"id": "u-1", "name": "SYN-NOTION-PERSON-186"}]},
        "Notes": {"type": "rich_text", "rich_text": [{"plain_text": "SYN-NOTES-186"}]},
    }
    hr = page(9, in_db(CLIENTS_DB), CLIENT_PROPS)
    hr["id"] = HR
    hr["properties"]["Name"]["title"] = [{"plain_text": "SYN-HR-186"}]
    return [page(1, in_db(PROJECTS_DB), project), page(2, in_db(CLIENTS_DB), CLIENT_PROPS), hr]


NOTION_USER_ID = "SYN-NOTION-USER-399"
MENTION_EMAIL = "sam.mention@example.com"


def _user_mention(text: str) -> dict[str, Any]:
    person = {"id": NOTION_USER_ID, "person": {"email": MENTION_EMAIL}}
    return {"plain_text": text, "mention": {"type": "user", "user": person}}


def _team_blocks() -> dict[str, list[dict[str, Any]]]:
    """The body of the project page: a Team table with a contact email column (AIAD-399)."""

    def row(*cells: str) -> dict[str, Any]:
        return {"type": "table_row", "table_row": {"cells": [[{"plain_text": c}] for c in cells]}}

    heading = {"type": "heading_2", "heading_2": {"rich_text": [{"plain_text": "Team"}]}}
    table = {"type": "table", "id": uid(70), "table": {"has_column_header": True}}
    rows = [
        row("Role", "Name", "Responsibilities", "Contact email"),
        row("Lead", "Alex Example", "Delivery", TEAM_EMAIL),
        row("Client sponsor", "Pat Example", f"Approvals, ask {TEAM_WRONG_CELL}", "x"),
        {
            "type": "table_row",
            "table_row": {
                "cells": [
                    [{"plain_text": "Dev"}],
                    [_user_mention("@Sam Sample")],
                    [{"plain_text": "Build"}],
                    [{"plain_text": ""}],
                ]
            },
        },
    ]
    return {uid(1).replace("-", ""): [heading, table], uid(70).replace("-", ""): rows}


@asynccontextmanager
async def _hubspot_factory(setup: ConnectorSetup) -> AsyncIterator[Connector]:
    headers = {"Authorization": f"Bearer {SECRETS['hubspot']}"}
    async with SourceClient(
        "hubspot", setup.base_url, setup.budget, post_allowlist=HUBSPOT_POSTS, headers=headers
    ) as client:
        yield HubSpotConnector(client)


def _asana_respond(request: httpx.Request) -> httpx.Response:
    """A fake Asana that ignores `opt_fields` and returns every field, so the test proves the
    mapping of the connector and not only its request."""
    # The ID of a person is not digits here, so the scan can look for it (AIAD-540).
    person = {"gid": ASANA_VALUES[8], "name": ASANA_VALUES[3], "email": ASANA_VALUES[4]}
    extra = {
        "notes": ASANA_VALUES[1],
        "html_notes": f"<body>{ASANA_VALUES[1]}</body>",
        "custom_fields": [{"gid": "515800", "name": "Field", "text_value": ASANA_VALUES[2]}],
        "followers": [person],
    }
    path = request.url.path
    if path == f"/api/1.0/projects/{ASANA_PROJECT}":
        project = {"gid": ASANA_PROJECT, "name": "SYN-ASANA-PROJECT-515", "archived": False}
        return httpx.Response(200, json={"data": {**project, **extra, "owner": person}})
    if path == "/api/1.0/tasks" and request.url.params.get("project") == ASANA_PROJECT:
        task = {
            "gid": "515100",
            "name": ASANA_VALUES[0],
            "completed": False,
            "assignee": person,
            # A project that is not selected: its ID is not stored. A section name and a
            # project name in the task are never stored (AIAD-527).
            "projects": [
                {"gid": ASANA_PROJECT, "name": ASANA_VALUES[7]},
                {"gid": ASANA_OTHER_PROJECT, "name": ASANA_VALUES[7]},
            ],
            "memberships": [
                {"project": {"gid": ASANA_PROJECT}, "section": {"name": ASANA_VALUES[6]}},
                {"project": {"gid": ASANA_OTHER_PROJECT}, "section": {"name": ASANA_VALUES[5]}},
            ],
            **extra,
        }
        return httpx.Response(200, json={"data": [task], "next_page": None})
    return httpx.Response(404, json={"errors": [{"message": "not found"}]})


def _setups() -> dict[str, ConnectorSetup]:
    async def excluded() -> list[str]:
        return [HR]

    def setup(source: str, config: dict[str, Any], **extra: str) -> ConnectorSetup:
        budget = RequestBudget(limit=10_000, window_seconds=60)
        credentials = {"secret": SECRETS[source], **extra}
        return ConnectorSetup(
            source, f"https://{HOSTS[source]}", credentials, budget, config, load_excluded=excluded
        )

    return {
        "moco": setup("moco", {}),  # no areas: the default area config (REQ-086)
        "jira": setup("jira", {"projects": ["ABC", "TAL"]}, account=JIRA_ACCOUNT),
        "notion": setup(
            "notion", {"projectsDatabaseId": PROJECTS_DB, "clientsDatabaseId": CLIENTS_DB}
        ),
        "hubspot": setup("hubspot", {}),
        "asana": setup("asana", {"workspaceGid": "515000", "projects": [ASANA_PROJECT]}),
    }


class Synced:
    def __init__(self, logs: str, moco_paths: set[str]) -> None:
        self.logs = logs
        self.moco_paths = moco_paths


@pytest.fixture
async def synced(
    migrated_url: str,
    clean_tenant: None,
    worker_engine: AsyncEngine,
    capsys: pytest.CaptureFixture[str],
) -> Synced:
    """A full backfill of the five sources; the logs are captured at DEBUG level."""
    configure_logging("DEBUG")
    responders: dict[str, Callable[[httpx.Request], httpx.Response]] = {
        "moco": moco_respond,
        "jira": jira_responder(_jira_data()),
        "notion": teamos_responder(_teamos_pages(), children=_team_blocks()),
        "hubspot": hubspot_respond,
        "asana": _asana_respond,
    }
    factories = {
        "moco": moco_factory,
        "jira": jira_factory,
        "notion": notion_factory,
        "hubspot": _hubspot_factory,
        "asana": asana_factory,
    }
    setups = _setups()
    recorders = {
        name: CallRecorder(fn, allowed_posts=("/v1/search", *HUBSPOT_POSTS))
        for name, fn in responders.items()
    }

    @asynccontextmanager
    async def open_connector(_tenant_id: str, source: str) -> AsyncIterator[Connector]:
        async with factories[source](setups[source]) as connector:
            yield connector

    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        for source in HOSTS:
            conn.execute(
                text("INSERT INTO app.connector (tenant_id, source) VALUES (:t, :s)"),
                {"t": TENANT, "s": source},
            )
    engine.dispose()
    with respx.mock(assert_all_called=False) as router:
        for name, recorder in recorders.items():
            router.route(host=HOSTS[name]).mock(side_effect=recorder)
        for source in HOSTS:
            await run_backfill(worker_engine, TENANT, source, open_connector)
    paths = {call.url.path for call in recorders["moco"].calls}
    return Synced(capsys.readouterr().out, paths)


@pytest.mark.req("REQ-077")
@pytest.mark.req("REQ-003")
@pytest.mark.req("REQ-004")
@pytest.mark.req("REQ-005")
@pytest.mark.req("REQ-006")
@pytest.mark.req("REQ-098")
def test_req077_scan_finds_no_never_store_value_after_a_full_sync(
    synced: Synced,
    migrated_url: str,
) -> None:
    dumped = _dump(migrated_url)
    # Control: every source wrote rows, so an empty scan is not an empty database.
    raw = dumped["raw.record"]
    for source in HOSTS:
        assert f'"source":"{source}"' in raw
    assert dumped["core.person"] and dumped["core.time_entry"]
    # Asana: the task is stored with its selected project only, and with no section name.
    assert re.search(rf'"project_gids":\s*\["{ASANA_PROJECT}"\]', raw)
    assert '"section_names"' not in raw
    assert _scan(dumped) == []


@pytest.mark.req("REQ-077")
def test_req077_scan_detects_a_planted_value(
    clean_tenant: None,
    migrated_url: str,
) -> None:
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO raw.record (tenant_id, source, entity, source_id, payload,"
                " payload_hash) VALUES (:t, 'moco', 'user', 'planted', CAST(:p AS jsonb), 'x')"
            ),
            {"t": TENANT, "p": json.dumps({"iban": "SYN-IBAN-0001"})},
        )
    engine.dispose()
    assert _scan(_dump(migrated_url)) == [("raw.record", "SYN-IBAN-0001")]


@pytest.mark.req("REQ-003")
@pytest.mark.req("REQ-077")
def test_req003_default_moco_areas_store_no_record_of_an_off_area(
    synced: Synced,
    migrated_url: str,
) -> None:
    off_area = ("employments", "companies", "invoices", "payment_schedules", "internal_hourly")
    assert not [p for p in synced.moco_paths if any(a in p for a in off_area)]
    entities = ", ".join(f"'{e}'" for e in sorted(DEFAULT_ENTITIES))
    moco = "source = 'moco' AND tenant_id = :t"
    # Each query counts the records that must not exist; MOCO projects keep ID and name only.
    forbidden = {
        "raw entity": f"raw.record WHERE {moco} AND entity NOT IN ({entities})",
        "client": f"core.client WHERE {moco}",
        "project detail": f"core.project WHERE {moco} AND (client_id IS NOT NULL"
        " OR status IS NOT NULL OR start_date IS NOT NULL OR end_date IS NOT NULL)",
        **{
            t: f"core.{t} WHERE tenant_id = :t"
            for t in ("employment_contract", "internal_cost_rate", "invoice", "planned_billing")
        },
        "budget": "core.budget WHERE tenant_id = :t",
    }
    engine = create_engine(migrated_url)
    with engine.connect() as conn:
        counts = {
            name: conn.execute(text(f"SELECT count(*) FROM {query}"), {"t": TENANT}).scalar_one()  # noqa: S608
            for name, query in forbidden.items()
        }
        users = conn.execute(
            text(f"SELECT count(*) FROM core.project WHERE {moco}"),  # noqa: S608
            {"t": TENANT},
        ).scalar_one()
    engine.dispose()
    assert {k: v for k, v in counts.items() if v} == {}
    assert users > 0  # control: the default areas did write MOCO project rows


@pytest.mark.req("REQ-070")
def test_req070_sync_logs_hold_no_credential_and_no_never_store_value(synced: Synced) -> None:
    assert synced.logs.strip(), "the sync wrote no log line, so the search proves nothing"
    leaked = [v for v in (*CREDENTIALS, *NEVER_STORE) if v in synced.logs]
    assert leaked == []


@pytest.mark.req("REQ-070")
async def test_req070_chat_logs_hold_no_credential_and_no_question_text(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """One chat turn through the model provider, on the success and the failure path."""
    configure_logging("DEBUG")
    settings = _settings("openai").model_copy(update={"openai_api_key": SecretStr(OPENAI_KEY)})
    provider = build_provider(settings, httpx.AsyncClient())
    failure = {"error": {"message": f"bad key {OPENAI_KEY}"}}
    messages = [{"role": "user", "content": QUESTION}]
    with respx.mock() as router:
        route = router.post(f"{BASE}/chat/completions")
        route.side_effect = [
            httpx.Response(200, json=_chat_body()),
            httpx.Response(401, json=failure),
        ]
        await provider.chat(messages)
        with pytest.raises(ModelProviderError):
            await provider.chat(messages)
    logs = capsys.readouterr().out
    assert logs.strip(), "the chat turn wrote no log line, so the search proves nothing"
    assert [v for v in (OPENAI_KEY, QUESTION) if v in logs] == []
