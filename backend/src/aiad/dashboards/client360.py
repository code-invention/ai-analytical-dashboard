"""Client 360 data from the curated v_client_360_* views (AIAD-182, REQ-030, REQ-017).

A source section is filled only when the client has a confirmed link to that source. Without
one, the section is exactly {"status": "no_linked_record"}. Revenue, forecast, margin and budget
burn are deferred (REQ-030, MOCO scope of 2026-11-30).
"""

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

NO_LINK: dict[str, object] = {"status": "no_linked_record"}
# The API calls the TeamOS source "teamos"; the tables say "notion".
_API_SOURCE = {"notion": "teamos"}
_PAGE_LIMIT = 5

_CLIENT = text("SELECT name FROM curated.v_entity_name WHERE kind = 'client' AND id = :id")
_LINKS = text(
    "SELECT entity_type, source, source_id, link_name FROM curated.v_client_360_link"
    " WHERE client_id = :id ORDER BY source, source_id"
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
_PAGES = text(
    "SELECT title, url, last_edited_at FROM curated.v_client_360_teamos"
    " WHERE client_id = :id ORDER BY last_edited_at DESC NULLS LAST, title LIMIT :limit"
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


async def list_clients(session: AsyncSession, q: str | None) -> list[dict[str, str]]:
    escaped = q.replace("!", "!!").replace("%", "!%").replace("_", "!_") if q else None
    rows = await session.execute(_CLIENTS, {"q": escaped})
    return [{"id": str(r.id), "name": r.name} for r in rows]


async def client_360(
    session: AsyncSession, client_id: uuid.UUID, start: date | None, end: date | None
) -> dict[str, object] | None:
    """Return the Client 360 body, or None when the client is not in the registry."""
    params: dict[str, Any] = {"id": client_id}
    client = (await session.execute(_CLIENT, params)).first()
    if client is None:
        return None
    links = (await session.execute(_LINKS, params)).all()
    # Level matters: HubSpot and TeamOS link the client, MOCO and Jira link its projects.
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
            }
            for r in links
        ],
        "hours": NO_LINK,
        "deals": NO_LINK,
        "delivery": NO_LINK,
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
    if "notion" in client_linked:
        rows = (await session.execute(_PAGES, {**params, "limit": _PAGE_LIMIT})).all()
        body["teamos"] = {
            "status": "ok",
            "pages": [
                {"title": r.title, "url": r.url, "lastEditedAt": _iso(r.last_edited_at)}
                for r in rows
            ],
        }
    return body
