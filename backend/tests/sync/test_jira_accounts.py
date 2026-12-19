"""The account report to Atlassian and the erasure of closed accounts (AIAD-517).

Atlassian is a respx mock. Each account ID is synthetic.
"""

import json
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta, timezone
from typing import Any
from unittest.mock import AsyncMock

import httpx
import pytest
import respx
import structlog
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine

from admin.test_credentials import KEY
from aiad.config import Settings
from aiad.sync import jira_accounts
from aiad.sync.budget import RequestBudget
from aiad.sync.credentials import parse_key, seal
from aiad.sync.http import ForbiddenMethodError, SourceClient, jira_gateway_url
from aiad.sync.jira_accounts import (
    KIND,
    MAX_ACCOUNTS,
    REPORT_PATH,
    Account,
    AccountReportError,
    closed_accounts,
    enqueue_reports,
    make_report_handler,
    report_accounts,
    report_body,
)
from aiad.sync.queue import Job
from aiad.sync.raw_writer import payload_hash
from db.conftest import migrated_url, owner_url  # noqa: F401
from sync.bearer import FakeBearer
from sync.conftest import OTHER_TENANT, TENANT

REPORT_URL = "https://api.atlassian.com" + REPORT_PATH
TOKEN = "-".join(("test", "access"))
WHEN = datetime(2026, 1, 5, 10, 0, tzinfo=UTC)
OPEN, CLOSED, BOTH = "syn-account-open", "syn-account-closed", "syn-account-both"
PERSON, SHARED = uuid.uuid4(), uuid.uuid4()


def _client() -> SourceClient:
    return SourceClient(
        "jira",
        "",
        RequestBudget(limit=10_000, window_seconds=60),
        post_allowlist=(REPORT_PATH,),
        refresh_bearer=FakeBearer(TOKEN, []),
        gateway=jira_gateway_url(),
    )


def _account(account_id: str) -> Account:
    return Account(account_id, WHEN)


@pytest.mark.req("REQ-077")
def test_req077_the_report_holds_the_id_and_the_read_time_in_utc_only() -> None:
    berlin = datetime(2026, 1, 5, 11, 0, 0, 123456, tzinfo=timezone(timedelta(hours=1)))
    assert report_body([Account(OPEN, berlin)]) == {
        "accounts": [{"accountId": OPEN, "updatedAt": "2026-01-05T10:00:00.123Z"}]
    }


@pytest.mark.req("REQ-077")
@pytest.mark.parametrize(
    ("response", "closed"),
    [
        (httpx.Response(204), []),
        (
            httpx.Response(
                200,
                json={
                    "accounts": [
                        {"accountId": CLOSED, "status": "closed"},
                        {"accountId": OPEN, "status": "updated"},
                        {"accountId": "syn-not-sent", "status": "closed"},
                    ]
                },
            ),
            [CLOSED],
        ),
        (httpx.Response(200, json={"accounts": []}), []),
    ],
)
def test_req077_only_a_sent_account_with_the_status_closed_is_erased(
    response: httpx.Response, closed: list[str]
) -> None:
    assert closed_accounts(response, [_account(OPEN), _account(CLOSED)]) == closed


@pytest.mark.req("REQ-077")
@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(400, json={"errorType": "x", "errorMessage": "syn secret text"}),
        httpx.Response(403),
        httpx.Response(503),
        httpx.Response(200, text="not json"),
        httpx.Response(200, json=[]),
        httpx.Response(200, json={"accounts": [{"accountId": OPEN}]}),
    ],
)
def test_req077_a_refused_or_unreadable_answer_fails_without_its_text(
    response: httpx.Response,
) -> None:
    with pytest.raises(AccountReportError) as failed:
        closed_accounts(response, [_account(OPEN)])
    assert "syn" not in str(failed.value)


@pytest.mark.req("REQ-067")
async def test_req067_the_client_allows_the_report_and_no_other_write() -> None:
    async with _client() as client:
        with pytest.raises(ForbiddenMethodError):
            await client.request("POST", "/ex/jira/rest/api/3/issue", json={})
        with pytest.raises(ForbiddenMethodError):
            await client.request("PUT", REPORT_PATH, json={})


# --- with a database -------------------------------------------------------------------------

CLEAN = (
    "DELETE FROM app.jira_account_report",
    "DELETE FROM app.connector_credential WHERE source = 'jira'",
    "DELETE FROM core.issue WHERE source = 'jira'",
    "DELETE FROM core.person_identity WHERE source = 'jira' OR external_id = 'syn-moco-1'",
    "DELETE FROM core.person WHERE name = 'Synthetic Reported'",
    "DELETE FROM raw.record WHERE source = 'jira'",
    "DELETE FROM app.job WHERE kind = 'jira.report_accounts'",
)


def _exec(url: str, sql: str, **params: Any) -> None:
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text(sql), params)
    engine.dispose()


def _rows(url: str, sql: str, **params: Any) -> list[tuple[Any, ...]]:
    engine = create_engine(url)
    with engine.connect() as conn:
        found = [tuple(row) for row in conn.execute(text(sql), params)]
    engine.dispose()
    return found


@pytest.fixture
def db(migrated_url: str) -> Iterator[str]:  # noqa: F811
    def clean() -> None:
        for statement in CLEAN:
            _exec(migrated_url, statement)

    clean()
    yield migrated_url
    clean()


def _record(
    url: str, entity: str, source_id: str, payload: dict[str, Any], hours: int = 1, tenant: str = ""
) -> None:
    _exec(
        url,
        "INSERT INTO raw.record (tenant_id, source, entity, source_id, payload, payload_hash,"
        " synced_at) VALUES (:t, 'jira', :e, :i, CAST(:p AS jsonb), 'h',"
        " now() - make_interval(hours => :h))",
        t=tenant or TENANT,
        e=entity,
        i=source_id,
        p=json.dumps(payload),
        h=hours,
    )


def _issue(url: str, source_id: str, account: str, person: uuid.UUID | None) -> None:
    _record(url, "issue", source_id, {"key": f"SYN-{source_id}", "assignee_id": account})
    _exec(
        url,
        "INSERT INTO core.issue (tenant_id, source, source_id, issue_key, status, created_at,"
        " assignee_id) VALUES (:t, 'jira', :i, :k, 'Open', '2026-01-05', :p)",
        t=TENANT,
        i=source_id,
        k=f"SYN-{source_id}",
        p=person,
    )


def _person(url: str, person: uuid.UUID, *identities: tuple[str, str]) -> None:
    _exec(
        url,
        "INSERT INTO core.person (id, tenant_id, name) VALUES (:p, :t, 'Synthetic Reported')",
        p=person,
        t=TENANT,
    )
    for source, external in identities:
        _exec(
            url,
            "INSERT INTO core.person_identity (tenant_id, person_id, source, external_id)"
            " VALUES (:t, :p, :s, :e)",
            t=TENANT,
            p=person,
            s=source,
            e=external,
        )


def _payload(url: str, entity: str, source_id: str) -> tuple[dict[str, Any], str]:
    ((payload, stored),) = _rows(
        url,
        "SELECT payload, payload_hash FROM raw.record WHERE source = 'jira' AND entity = :e"
        " AND source_id = :i",
        e=entity,
        i=source_id,
    )
    return payload, stored


def _sent(router: respx.MockRouter) -> list[list[str]]:
    return [
        [a["accountId"] for a in json.loads(call.request.content)["accounts"]]
        for call in router.calls
    ]


async def _report(engine: AsyncEngine, *answers: httpx.Response) -> list[list[str]]:
    with respx.mock(assert_all_called=False) as router:
        router.post(REPORT_URL).mock(side_effect=list(answers))
        async with _client() as client:
            await report_accounts(engine, TENANT, client)
        assert all(c.request.headers["Authorization"] == f"Bearer {TOKEN}" for c in router.calls)
        return _sent(router)


@pytest.mark.integration
@pytest.mark.req("REQ-077")
async def test_req077_each_stored_account_is_reported_once_per_cycle_with_its_oldest_read_time(
    worker_engine: AsyncEngine, db: str
) -> None:
    _record(db, "issue", "1", {"assignee_id": OPEN}, hours=2)
    _record(db, "issue_status_change", "1-1", {"author_id": OPEN}, hours=50)
    _record(db, "issue_status_change", "1-2", {"author_id": BOTH})
    # No account, an account that must not be reported, and another tenant.
    _record(db, "issue", "2", {"assignee_id": None})
    _record(db, "issue", "3", {"assignee_id": "unknown"})
    _record(db, "issue", "4", {"assignee_id": "syn-other-tenant"}, tenant=OTHER_TENANT)
    with respx.mock() as router:
        router.post(REPORT_URL).respond(204)
        async with _client() as client:
            await report_accounts(worker_engine, TENANT, client)
            await report_accounts(worker_engine, TENANT, client)
        assert _sent(router) == [[BOTH, OPEN]]
        (call,) = router.calls
        read_at = json.loads(call.request.content)["accounts"][1]["updatedAt"]
    age = datetime.now(UTC) - datetime.fromisoformat(read_at)
    assert timedelta(hours=49) < age < timedelta(hours=51)
    # After the cycle the account is due again; the other one is not.
    _exec(
        db,
        "UPDATE app.jira_account_report SET reported_at = now() - interval '7 days 1 minute'"
        " WHERE account_id = :a",
        a=OPEN,
    )
    assert await _report(worker_engine, httpx.Response(204)) == [[OPEN]]


@pytest.mark.integration
@pytest.mark.req("REQ-077")
async def test_req077_a_closed_account_leaves_raw_and_core_and_the_issues_stay(
    worker_engine: AsyncEngine, db: str
) -> None:
    _person(db, PERSON, ("jira", CLOSED))
    _person(db, SHARED, ("jira", BOTH), ("moco", "syn-moco-1"))
    _issue(db, "1", CLOSED, PERSON)
    _issue(db, "2", BOTH, SHARED)
    _issue(db, "3", OPEN, None)
    _record(db, "issue_status_change", "3-1", {"author_id": CLOSED, "to": "Done"})
    answer = {"accounts": [{"accountId": a, "status": "closed"} for a in (CLOSED, BOTH)]}
    with structlog.testing.capture_logs() as logs:
        await _report(worker_engine, httpx.Response(200, json=answer))
    for entity, source_id, expected in (
        ("issue", "1", {"key": "SYN-1", "assignee_id": None}),
        ("issue", "2", {"key": "SYN-2", "assignee_id": None}),
        ("issue_status_change", "3-1", {"author_id": None, "to": "Done"}),
    ):
        assert _payload(db, entity, source_id) == (expected, payload_hash(expected))
    assert _payload(db, "issue", "3") == ({"key": "SYN-3", "assignee_id": OPEN}, "h")
    assert _rows(db, "SELECT source_id, assignee_id FROM core.issue ORDER BY source_id") == [
        ("1", None),
        ("2", None),
        ("3", None),
    ]
    # The person that MOCO also knows stays, without the Jira link.
    people = "SELECT id FROM core.person WHERE name = 'Synthetic Reported'"
    assert _rows(db, people) == [(SHARED,)]
    identities = "SELECT source, external_id FROM core.person_identity WHERE person_id = :p"
    assert _rows(db, identities, p=SHARED) == [("moco", "syn-moco-1")]
    assert _rows(db, "SELECT account_id FROM app.jira_account_report") == [(OPEN,)]
    (line,) = [entry for entry in logs if entry["event"] == "jira_accounts_reported"]
    assert (line["reported"], line["closed"], line["records_changed"]) == (3, 2, 3)
    assert "syn-account" not in json.dumps(logs, default=str)


@pytest.mark.integration
@pytest.mark.req("REQ-077")
async def test_req077_an_updated_account_changes_no_record(
    worker_engine: AsyncEngine, db: str
) -> None:
    _issue(db, "1", OPEN, None)
    answer = {"accounts": [{"accountId": OPEN, "status": "updated"}]}
    await _report(worker_engine, httpx.Response(200, json=answer))
    assert _payload(db, "issue", "1") == ({"key": "SYN-1", "assignee_id": OPEN}, "h")


@pytest.mark.integration
@pytest.mark.req("REQ-077")
async def test_req077_a_failed_batch_keeps_the_batch_before_it_as_reported(
    worker_engine: AsyncEngine, db: str
) -> None:
    ids = [f"syn-{n:03d}" for n in range(MAX_ACCOUNTS + 2)]
    for n, account in enumerate(ids):
        _record(db, "issue", str(n), {"assignee_id": account})
    with pytest.raises(AccountReportError, match="status 503"):
        await _report(worker_engine, httpx.Response(204), httpx.Response(503))
    assert await _report(worker_engine, httpx.Response(204)) == [ids[MAX_ACCOUNTS:]]


@pytest.mark.integration
@pytest.mark.req("REQ-077")
async def test_req077_an_account_that_is_no_longer_stored_leaves_the_report_table(
    worker_engine: AsyncEngine, db: str
) -> None:
    _record(db, "issue", "1", {"assignee_id": OPEN})
    await _report(worker_engine, httpx.Response(204))
    _exec(db, "DELETE FROM raw.record WHERE source_id = '1'")
    assert await _report(worker_engine) == []
    assert _rows(db, "SELECT account_id FROM app.jira_account_report") == []


def _credential(url: str, tenant: str, kind: str) -> None:
    values = (
        {"access_token": TOKEN, "refresh_token": "-".join(("test", "refresh"))}
        if kind == "oauth"
        else {"account": "admin@example.com", "secret": "-".join(("test", "key"))}
    )
    _exec(
        url,
        "INSERT INTO app.connector_credential (tenant_id, source, ciphertext, kind)"
        " VALUES (:t, 'jira', :b, :k)",
        t=tenant,
        b=seal(parse_key(KEY), tenant, "jira", values),
        k=kind,
    )


def _job() -> Job:
    return Job(uuid.uuid4(), TENANT, "low", KIND, {}, 1, 5, "w")


@pytest.mark.integration
@pytest.mark.req("REQ-097")
async def test_req097_only_a_tenant_with_a_jira_sign_in_gets_one_job(
    worker_engine: AsyncEngine, db: str
) -> None:
    _credential(db, TENANT, "oauth")
    _credential(db, OTHER_TENANT, "api_key")
    await enqueue_reports(worker_engine)
    await enqueue_reports(worker_engine)
    assert _rows(db, "SELECT tenant_id, lane FROM app.job WHERE kind = :k", k=KIND) == [
        (TENANT, "low")
    ]


@pytest.mark.integration
@pytest.mark.req("REQ-097")
@pytest.mark.parametrize("kind", ["oauth", "api_key", None])
async def test_req097_the_job_reports_with_the_sign_in_and_does_nothing_without_one(
    worker_engine: AsyncEngine, db: str, kind: str | None
) -> None:
    _record(db, "issue", "1", {"assignee_id": OPEN})
    if kind:
        _credential(db, TENANT, kind)
    settings = Settings(aiad_env="dev").model_copy(
        update={"credentials_encryption_key": SecretStr(KEY)}
    )
    with respx.mock(assert_all_called=False) as router:
        router.post(REPORT_URL).respond(204)
        await make_report_handler(worker_engine, settings)(AsyncMock(), _job())
        assert _sent(router) == ([[OPEN]] if kind == "oauth" else [])


@pytest.mark.req("REQ-097")
async def test_req097_a_failed_tick_is_logged_and_does_not_raise() -> None:
    class Broken:
        def connect(self) -> Any:
            raise OSError("synthetic")

    with structlog.testing.capture_logs() as logs:
        await jira_accounts.enqueue_reports(Broken())  # type: ignore[arg-type]
    assert logs == [
        {"event": "jira_report_tick_failed", "error_type": "OSError", "log_level": "error"}
    ]
