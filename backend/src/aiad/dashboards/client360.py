"""Client 360 data from the curated v_client_360_* views (AIAD-182, REQ-030, REQ-017).

A source section is filled only when the client has a confirmed link to that source. Without
one, the section is exactly {"status": "no_linked_record"}. Revenue, forecast, margin and budget
burn are deferred (REQ-030, MOCO scope of 2026-11-30).
"""

import re
import uuid
from datetime import date
from decimal import Decimal
from typing import Any
from urllib.parse import quote

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.safe_text import clean_section, clean_team
from aiad.safe_url import safe_url
from aiad.sync.http import InvalidBaseUrlError, validate_base_url

NO_LINK: dict[str, object] = {"status": "no_linked_record"}
# The API calls the TeamOS source "teamos"; the tables say "notion".
_API_SOURCE = {"notion": "teamos"}
_PROJECT_LIMIT = 20
_NOTION_PAGE_ID = re.compile(r"[0-9a-fA-F]{32}")
# Web UI paths of the source systems (MOCO: /projects/<id>, Jira: /browse/<project key>).
_WEB_PATH = {"moco": "/projects/", "jira": "/browse/"}

_CLIENT = text("SELECT name FROM curated.v_entity_name WHERE kind = 'client' AND id = :id")
_LINKS = text(
    "SELECT entity_type, source, source_id, link_name FROM curated.v_client_360_link"
    " WHERE client_id = :id ORDER BY source, source_id"
)
_BASE_URLS = text(
    "SELECT source, config->>'baseUrl' AS base_url FROM app.connector"
    " WHERE source IN ('moco', 'jira')"
)
_HOURS = text(
    "SELECT person_id, person_name, sum(hours) AS hours FROM curated.v_client_360_hours"
    " WHERE client_id = :id AND (CAST(:start AS date) IS NULL OR entry_date >= :start)"
    " AND (CAST(:end AS date) IS NULL OR entry_date <= :end)"
    " GROUP BY person_id, person_name ORDER BY sum(hours) DESC, person_name"
)
_DEALS = text(
    "SELECT deal_id, deal_name, stage, amount, currency, close_date FROM curated.v_client_360_deal"
    " WHERE client_id = :id ORDER BY close_date NULLS LAST, deal_name"
)
_DELIVERY = text(
    "SELECT project_id, project_name, as_of_day, open_issues, overdue_issues, overdue_share,"
    " sprint_completion, open_bugs FROM curated.v_client_360_delivery"
    " WHERE client_id = :id ORDER BY project_name"
)
_TASKS = text(
    "SELECT project_id, project_name, open_tasks, overdue_tasks, completed_tasks"
    " FROM curated.v_client_360_tasks WHERE client_id = :id ORDER BY project_name, project_id"
)
# A task of two linked projects is in two project rows: the totals count it once.
_TASK_TOTALS = text(
    "SELECT count(DISTINCT w.work_item_id) FILTER (WHERE NOT w.completed) AS open_tasks,"
    " count(DISTINCT w.work_item_id) FILTER (WHERE w.is_overdue) AS overdue_tasks"
    " FROM curated.v_work_item w WHERE (w.tenant_id, w.project_id) IN"
    " (SELECT tenant_id, project_id FROM curated.v_client_360_tasks WHERE client_id = :id)"
)
_PROJECTS = text(
    "SELECT project_id, project_name, status, url, last_edited_at, start_date, links,"
    " overview, success_criteria, business_value, team"
    " FROM curated.v_client_360_teamos"
    " WHERE client_id = :id ORDER BY last_edited_at DESC NULLS LAST, project_name LIMIT :limit"
)
_CLIENTS = text(
    "SELECT id, name FROM curated.v_entity_name WHERE kind = 'client'"
    " AND (CAST(:q AS text) IS NULL OR name ILIKE '%' || :q || '%' ESCAPE '!')"
    " ORDER BY lower(name), id"
)


def _number(value: Any) -> float | None:
    return None if value is None else float(value)


def _iso(value: Any) -> str | None:
    return None if value is None else str(value.isoformat())


_LINK_KEYS = (
    "prd",
    "figma",
    "githubBackend",
    "githubFrontend",
    "board",
    "sharedFolder",
    "teamsChannel",
)


def _links(value: Any) -> dict[str, str]:
    """Known keys with an http(s) URL only; checked again here, whatever the store holds."""
    if not isinstance(value, dict):
        return {}
    out: dict[str, str] = {}
    for key in _LINK_KEYS:
        if (url := safe_url(value.get(key))) is not None:
            out[key] = url
    return out


async def list_clients(session: AsyncSession, q: str | None) -> list[dict[str, str]]:
    escaped = q.replace("!", "!!").replace("%", "!%").replace("_", "!_") if q else None
    rows = await session.execute(_CLIENTS, {"q": escaped})
    return [{"id": str(r.id), "name": r.name} for r in rows]


def _source_url(source: str, source_id: str, base_urls: dict[str, str]) -> str | None:
    """Build the web URL of a source record on the server; never from record content (OWASP A10).

    HubSpot stays None: its web URL needs the portal ID, which AIAD does not store.
    """
    if source in _WEB_PATH:
        base = base_urls.get(source)
        return None if base is None else base + _WEB_PATH[source] + quote(source_id, safe="")
    if source == "notion":
        page_id = source_id.replace("-", "")
        return f"https://www.notion.so/{page_id}" if _NOTION_PAGE_ID.fullmatch(page_id) else None
    return None


async def _connector_origins(session: AsyncSession) -> dict[str, str]:
    origins: dict[str, str] = {}
    for row in await session.execute(_BASE_URLS):
        try:
            origins[row.source] = validate_base_url(row.source, row.base_url or "")
        except InvalidBaseUrlError:
            continue
    return origins


async def client_360(
    session: AsyncSession, client_id: uuid.UUID, start: date | None, end: date | None
) -> dict[str, object] | None:
    """Return the Client 360 body, or None when the client is not in the registry."""
    params: dict[str, Any] = {"id": client_id}
    client = (await session.execute(_CLIENT, params)).first()
    if client is None:
        return None
    links = (await session.execute(_LINKS, params)).all()
    base_urls = await _connector_origins(session)
    # Level matters: HubSpot and TeamOS link the client; MOCO, Jira and Asana link its projects.
    client_linked = {r.source for r in links if r.entity_type == "client"}
    project_linked = {r.source for r in links if r.entity_type == "project"}
    body: dict[str, object] = {
        "clientId": str(client_id),
        "name": client.name,
        "links": [
            {
                "source": _API_SOURCE.get(r.source, r.source),
                "sourceId": r.source_id,
                "name": r.link_name,
                "url": _source_url(r.source, r.source_id, base_urls),
            }
            for r in links
        ],
        "hours": NO_LINK,
        "deals": NO_LINK,
        "delivery": NO_LINK,
        "tasks": NO_LINK,
        "teamos": NO_LINK,
    }
    if "moco" in project_linked:
        rows = (await session.execute(_HOURS, {**params, "start": start, "end": end})).all()
        people = [
            {"personId": str(r.person_id), "name": r.person_name, "hours": float(r.hours)}
            for r in rows
        ]
        body["hours"] = {
            "status": "ok",
            "from": _iso(start),
            "to": _iso(end),
            "total": float(sum((r.hours for r in rows), Decimal(0))),
            "persons": people,
        }
    if "hubspot" in client_linked:
        rows = (await session.execute(_DEALS, params)).all()
        body["deals"] = {
            "status": "ok",
            "deals": [
                {
                    "id": str(r.deal_id),
                    "name": r.deal_name,
                    "stage": r.stage,
                    "amount": _number(r.amount),
                    "currency": r.currency,
                    "closeDate": _iso(r.close_date),
                }
                for r in rows
            ],
        }
    if "jira" in project_linked:
        rows = (await session.execute(_DELIVERY, params)).all()
        body["delivery"] = {
            "status": "ok",
            "projects": [
                {
                    "projectId": str(r.project_id),
                    "name": r.project_name,
                    "asOfDay": _iso(r.as_of_day),
                    "openIssues": r.open_issues,
                    "overdueIssues": r.overdue_issues,
                    "overdueShare": _number(r.overdue_share),
                    "sprintCompletion": _number(r.sprint_completion),
                    "openBugs": r.open_bugs,
                }
                for r in rows
            ],
        }
    if "asana" in project_linked:
        rows = (await session.execute(_TASKS, params)).all()
        totals = (await session.execute(_TASK_TOTALS, params)).one()
        # Counts only: an Asana task has no name and no person in AIAD (REQ-098).
        body["tasks"] = {
            "status": "ok",
            "totals": {"openTasks": totals.open_tasks, "overdueTasks": totals.overdue_tasks},
            "projects": [
                {
                    "projectId": str(r.project_id),
                    "name": r.project_name,
                    "openTasks": r.open_tasks,
                    "overdueTasks": r.overdue_tasks,
                    "completedTasks": r.completed_tasks,
                }
                for r in rows
            ],
        }
    if "notion" in client_linked:
        rows = (await session.execute(_PROJECTS, {**params, "limit": _PROJECT_LIMIT})).all()
        body["teamos"] = {
            "status": "ok",
            "projects": [
                {
                    "projectId": str(r.project_id),
                    "name": r.project_name,
                    "status": r.status,
                    "url": r.url,
                    "lastEditedAt": _iso(r.last_edited_at),
                    "startDate": _iso(r.start_date),
                    "links": _links(r.links),
                    "overview": clean_section(r.overview),
                    "successCriteria": clean_section(r.success_criteria),
                    "businessValue": clean_section(r.business_value),
                    "team": clean_team(r.team),
                }
                for r in rows
            ],
        }
    return body
