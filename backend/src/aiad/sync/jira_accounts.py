"""Report the stored Jira account IDs to Atlassian and erase closed accounts (AIAD-517, REQ-077).

Atlassian requires this from an OAuth 2.0 (3LO) app that stores personal data (user privacy
guide for developers, "Report accounts for OAuth 2.0 authorization code grants (3LO) apps").
AIAD stores account IDs only: no Jira name, email or avatar.

- A tick queues one job for each tenant that has a Jira sign-in. A tenant with an API token is not
  a user of the app, so it has no job. A paused Jira source still reports: the stored IDs stay,
  and the call reads nothing from Jira.
- The job sends the IDs that AIAD did not report in the last 7 days, at most 90 in one call. Each
  ID goes with the oldest time that a stored record with this ID was read.
- "closed": the ID leaves `raw` and `core` in the same transaction that records the report.
- "updated": a name or an email changed. AIAD stores neither, so there is nothing to change.

Logs carry counts only.
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import httpx
import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.config import Settings
from aiad.metrics.refresh import refresh_issues
from aiad.sync.budget import RequestBudget
from aiad.sync.credentials import load_credentials, parse_key
from aiad.sync.factories import DEFAULT_WINDOW_SECONDS, oauth_access
from aiad.sync.http import SourceClient, jira_gateway_url
from aiad.sync.oauth_tokens import OAuthClient
from aiad.sync.queue import Job, enqueue
from aiad.sync.raw_writer import payload_hash
from aiad.sync.reconcile import delete_people
from aiad.sync.worker import Handler
from aiad.tenancy.worker import run_job

KIND = "jira.report_accounts"
SOURCE = "jira"
REPORT_PATH = "/app/report-accounts/"
# Atlassian: up to 90 accounts in one request, and one report per account in a cycle of 7 days.
MAX_ACCOUNTS = 90
CYCLE_DAYS = 7
# More often than the cycle, so that an account waits at most some hours after its 7 days. The
# jitter keeps the calls away from fixed times, as Atlassian asks.
TICK_HOURS = 6
TICK_JITTER_SECONDS = 1800
# A few calls per run: a low limit is enough.
_CALLS_PER_WINDOW = 30
# The stored field that holds an account ID, for each raw entity.
_FIELDS: Mapping[str, str] = {"issue": "assignee_id", "issue_status_change": "author_id"}

logger = structlog.get_logger()

_TENANTS = text("SELECT app.worker_tenants()")
_SIGNED_IN = text(
    "SELECT EXISTS (SELECT 1 FROM app.connector_credential"
    " WHERE source = 'jira' AND kind = 'oauth')"
)
_STORED = (
    "SELECT payload ->> 'assignee_id' AS account_id, synced_at FROM raw.record"
    " WHERE tenant_id = current_setting('app.tenant_id') AND source = 'jira' AND entity = 'issue'"
    " UNION ALL SELECT payload ->> 'author_id', synced_at FROM raw.record"
    " WHERE tenant_id = current_setting('app.tenant_id') AND source = 'jira'"
    " AND entity = 'issue_status_change'"
    # An identity has no read time: it counts only when no record holds the ID.
    " UNION ALL SELECT external_id, NULL FROM core.person_identity"
    " WHERE tenant_id = current_setting('app.tenant_id') AND source = 'jira'"
)
# `unknown` is the ID that Atlassian gives for a user it cannot name: it must not be reported.
_DUE = text(
    f"WITH stored AS ({_STORED})"  # noqa: S608 - fixed SQL text, no input
    " SELECT s.account_id, COALESCE(min(s.synced_at), now()) AS read_at FROM stored s"
    " WHERE s.account_id NOT IN ('', 'unknown') AND NOT EXISTS ("
    "  SELECT 1 FROM app.jira_account_report r WHERE r.account_id = s.account_id"
    "  AND r.reported_at > now() - make_interval(days => :days))"
    " GROUP BY s.account_id ORDER BY s.account_id"
)
_FORGET = text(
    f"WITH stored AS ({_STORED})"  # noqa: S608 - fixed SQL text, no input
    " DELETE FROM app.jira_account_report r"
    " WHERE NOT EXISTS (SELECT 1 FROM stored s WHERE s.account_id = r.account_id)"
)
_REPORTED = text(
    "INSERT INTO app.jira_account_report (tenant_id, account_id)"
    " SELECT current_setting('app.tenant_id'), unnest(CAST(:ids AS text[]))"
    " ON CONFLICT (tenant_id, account_id) DO UPDATE SET reported_at = now()"
)
_UNREPORT = text("DELETE FROM app.jira_account_report WHERE account_id = ANY(CAST(:ids AS text[]))")
_RECORDS = text(
    "SELECT source_id, payload FROM raw.record WHERE tenant_id = current_setting('app.tenant_id')"
    " AND source = 'jira' AND entity = :entity"
    " AND payload ->> CAST(:field AS text) = ANY(CAST(:ids AS text[])) FOR UPDATE"
)
_SET_RECORD = text(
    "UPDATE raw.record SET payload = CAST(:payload AS jsonb), payload_hash = :hash"
    " WHERE tenant_id = current_setting('app.tenant_id') AND source = 'jira'"
    " AND entity = :entity AND source_id = :id"
)
_UNASSIGN = text(
    "UPDATE core.issue SET assignee_id = NULL WHERE tenant_id = current_setting('app.tenant_id')"
    " AND source = 'jira' AND source_id = ANY(CAST(:ids AS text[])) AND assignee_id IS NOT NULL"
)


class AccountReportError(Exception):
    """Atlassian did not accept a report. Carries the HTTP status only."""


@dataclass(frozen=True)
class Account:
    account_id: str
    read_at: datetime


def _rfc3339(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def report_body(accounts: Sequence[Account]) -> dict[str, Any]:
    return {
        "accounts": [
            {"accountId": a.account_id, "updatedAt": _rfc3339(a.read_at)} for a in accounts
        ]
    }


def closed_accounts(response: httpx.Response, sent: Sequence[Account]) -> list[str]:
    """The sent IDs that Atlassian names as closed. An ID that was not sent is ignored."""
    if response.status_code == 204:
        return []
    if response.status_code != 200:
        raise AccountReportError(f"status {response.status_code}")
    try:
        rows = response.json()["accounts"]
        closed = {row["accountId"] for row in rows if row["status"] == "closed"}
    except (ValueError, KeyError, TypeError):
        raise AccountReportError("status 200 with an unknown body") from None
    return sorted(closed & {a.account_id for a in sent})


async def _due(session: AsyncSession) -> list[Account]:
    """The accounts to report now. Entries of IDs that AIAD no longer stores go first."""
    await session.execute(_FORGET)
    rows = await session.execute(_DUE, {"days": CYCLE_DAYS})
    return [Account(row.account_id, row.read_at) for row in rows]


async def erase_accounts(session: AsyncSession, ids: Sequence[str]) -> int:
    """Remove the account IDs from each place that stores them; returns the changed records.

    The issue and the status change stay, without a person. The hash follows the payload. A person
    with no other identity goes; a person that is also in MOCO stays, without the Jira link.
    """
    changed = 0
    for entity, field in _FIELDS.items():
        params = {"entity": entity, "field": field, "ids": list(ids)}
        rows = (await session.execute(_RECORDS, params)).all()
        updates = []
        for row in rows:
            payload = {**row.payload, field: None}
            updates.append(
                {
                    "entity": entity,
                    "id": row.source_id,
                    "payload": json.dumps(payload),
                    "hash": payload_hash(payload),
                }
            )
        if updates:
            await session.execute(_SET_RECORD, updates)
            changed += len(updates)
        if entity == "issue" and rows:
            await session.execute(_UNASSIGN, {"ids": [row.source_id for row in rows]})
    people = await delete_people(session, SOURCE, list(ids))
    await session.execute(_UNREPORT, {"ids": list(ids)})
    if changed or people:
        await refresh_issues(session)
    return changed


async def report_accounts(engine: AsyncEngine, tenant_id: str, client: SourceClient) -> None:
    """Report the due accounts of one tenant, one committed batch after the other.

    A failed call stops the run. The batches before it are recorded, so the retry of the job does
    not report them again in this cycle.
    """
    due = await run_job(engine, tenant_id, _due)
    closed_total = erased = 0
    for start in range(0, len(due), MAX_ACCOUNTS):
        batch = due[start : start + MAX_ACCOUNTS]
        response = await client.request("POST", REPORT_PATH, json=report_body(batch))
        closed = closed_accounts(response, batch)
        if "cycle-period" in response.headers:
            # The guide gives no unit for this header, so a person must read it (AIAD-506).
            logger.warning("jira_report_cycle_period", value=response.headers["cycle-period"][:40])

        async def record(
            session: AsyncSession,
            closed: list[str] = closed,
            batch: list[Account] = batch,
        ) -> int:
            await session.execute(_REPORTED, {"ids": [a.account_id for a in batch]})
            return await erase_accounts(session, closed) if closed else 0

        erased += await run_job(engine, tenant_id, record)
        closed_total += len(closed)
    logger.info(
        "jira_accounts_reported",
        tenant_id=tenant_id,
        reported=len(due),
        closed=closed_total,
        records_changed=erased,
    )


def make_report_handler(
    engine: AsyncEngine, settings: Settings, *, oauth_client: OAuthClient | None = None
) -> Handler:
    async def handle_report(_session: AsyncSession, job: Job) -> None:
        key = parse_key(settings.credentials_encryption_key.get_secret_value())

        async def read(session: AsyncSession) -> dict[str, str] | None:
            return await load_credentials(session, key, job.tenant_id, SOURCE)

        credentials = await run_job(engine, job.tenant_id, read)
        bearer = credentials and oauth_access(
            engine, settings, key, job.tenant_id, SOURCE, credentials, oauth_client=oauth_client
        )
        if not bearer:
            return  # the sign-in is gone, or an API token replaced it
        budget = RequestBudget(limit=_CALLS_PER_WINDOW, window_seconds=DEFAULT_WINDOW_SECONDS)
        async with SourceClient(
            SOURCE,
            "",
            budget,
            post_allowlist=(REPORT_PATH,),
            refresh_bearer=bearer,
            gateway=jira_gateway_url(),
        ) as client:
            await report_accounts(engine, job.tenant_id, client)

    return handle_report


async def enqueue_reports(engine: AsyncEngine) -> None:
    """Queue one job per tenant with a Jira sign-in; a failing tenant is logged, the rest run."""
    try:
        async with engine.connect() as conn:
            tenants = [row[0] for row in await conn.execute(_TENANTS)]
    except Exception as error:
        logger.error("jira_report_tick_failed", error_type=type(error).__name__)
        return
    for tenant in tenants:

        async def job(session: AsyncSession, tenant: str = tenant) -> bool:
            if not await session.scalar(_SIGNED_IN):
                return False
            return await enqueue(session, tenant, KIND, "low", dedupe_key=KIND)

        try:
            await run_job(engine, tenant, job)
        except Exception as error:
            logger.error(
                "jira_report_enqueue_failed", tenant_id=tenant, error_type=type(error).__name__
            )
