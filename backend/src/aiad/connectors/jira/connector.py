"""Jira Cloud connector (REQ-004, REQ-010, REQ-077): read-only, selected projects, never TAL.

Entities: issue, sprint, issue_status_change. The cursor of a page is `issues:<token>`; the
first page of a run holds the sprints and its cursor is `issues:`. An incremental run reads
issues updated in the last `INCREMENTAL_WINDOW` and relies on the idempotent upsert, so the
hourly schedule overlaps on purpose.
"""

import re
from collections.abc import AsyncIterator, Iterable, Mapping, Sequence
from typing import Any

from aiad.connectors.jira import mapping
from aiad.sync.contract import ConnectorDescription, RawRecord, SyncPage
from aiad.sync.http import SourceClient

SOURCE = "jira"
INCREMENTAL_WINDOW = "-2h"
DEFAULT_SPRINT_FIELD = "customfield_10020"
PAGE_SIZE = 100
_PROJECT_KEY = re.compile(r"[A-Z][A-Z0-9_]{1,9}")
_ISSUE_KEY = re.compile(r"([A-Z][A-Z0-9_]{1,9})-[0-9]{1,9}")
_CURSOR = "issues:"


def selected_projects(keys: Iterable[str]) -> list[str]:
    """Valid, upper-cased, de-duplicated keys without TAL; an invalid key fails fast."""
    chosen: dict[str, None] = {}
    for raw in keys:
        key = raw.strip().upper()
        if not _PROJECT_KEY.fullmatch(key):
            raise ValueError("invalid Jira project key")
        if not mapping.is_excluded(key):
            chosen[key] = None
    return list(chosen)


class JiraConnector:
    def __init__(
        self,
        client: SourceClient,
        projects: Sequence[str],
        *,
        sprint_field: str = DEFAULT_SPRINT_FIELD,
    ) -> None:
        self._client = client
        self._projects = selected_projects(projects)
        self._sprint_field = sprint_field

    def describe(self) -> ConnectorDescription:
        return ConnectorDescription(SOURCE, mapping.ALLOWLISTS)

    async def test_connection(self) -> bool:
        return (await self._client.get("/rest/api/3/myself")).status_code == 200

    def backfill(self, cursor: str | None) -> AsyncIterator[SyncPage]:
        return self._run(cursor, since=None)

    def incremental(self, cursor: str | None) -> AsyncIterator[SyncPage]:
        return self._run(cursor, since=INCREMENTAL_WINDOW)

    async def reconcile(self) -> Mapping[str, frozenset[str]]:
        issues: set[str] = set()
        async for page, _ in self._issue_pages(None, None, "key,project"):
            issues.update(str(raw["id"]) for raw in page)
        sprints = {str(s["id"]) async for s in self._sprints()}
        return {"issue": frozenset(issues), "sprint": frozenset(sprints)}

    async def live_lookup(self, kind: str, ref: str) -> Mapping[str, Any]:
        """Comments are fetched, never stored. Only selected, non-TAL projects answer."""
        match = _ISSUE_KEY.fullmatch(ref)
        if kind != "comments" or match is None or match[1] not in self._projects:
            return {}
        response = await self._client.get(f"/rest/api/3/issue/{ref}/comment")
        response.raise_for_status()
        return dict(response.json())

    def _jql(self, since: str | None) -> str:
        projects = ", ".join(self._projects)
        clause = f" AND updated >= {since}" if since else ""
        return f"project in ({projects}){clause} ORDER BY id ASC"

    async def _run(self, cursor: str | None, since: str | None) -> AsyncIterator[SyncPage]:
        if not self._projects:
            yield SyncPage([], None)
            return
        resume = cursor is not None and cursor.startswith(_CURSOR)
        if not resume:
            sprints = [
                RawRecord("sprint", str(s["id"]), mapping.map_sprint(s))
                async for s in self._sprints()
            ]
            yield SyncPage(sprints, _CURSOR)
        token = cursor[len(_CURSOR) :] if resume and cursor else None
        async for page_issues, next_token in self._issue_pages(token, since, self._fields()):
            records: list[RawRecord] = []
            for raw in page_issues:
                records.append(self._issue_record(raw))
                records.extend(
                    RawRecord("issue_status_change", source_id, fields)
                    for source_id, fields in mapping.status_changes(raw)
                )
            yield SyncPage(records, None if next_token is None else f"{_CURSOR}{next_token}")

    def _issue_record(self, raw: Mapping[str, Any]) -> RawRecord:
        return RawRecord("issue", str(raw["id"]), mapping.map_issue(raw, self._sprint_field))

    def _fields(self) -> str:
        names = "project,issuetype,status,priority,assignee,created,updated,resolutiondate,parent"
        return f"{names},{self._sprint_field}"

    async def _issue_pages(
        self, token: str | None, since: str | None, fields: str
    ) -> AsyncIterator[tuple[list[Mapping[str, Any]], str | None]]:
        while True:
            params: dict[str, Any] = {
                "jql": self._jql(since),
                "fields": fields,
                "maxResults": PAGE_SIZE,
            }
            if fields != "key,project":
                params["expand"] = "changelog"
            if token:
                params["nextPageToken"] = token
            response = await self._client.get("/rest/api/3/search/jql", params=params)
            response.raise_for_status()
            body = response.json()
            # Second guard: a TAL issue is dropped even if the query returned it.
            issues = [i for i in body.get("issues", []) if not self._is_tal(i)]
            token = body.get("nextPageToken")
            yield issues, token
            if not token:
                return

    @staticmethod
    def _is_tal(raw: Mapping[str, Any]) -> bool:
        project = (raw.get("fields") or {}).get("project") or {}
        key = str(project.get("key") or str(raw.get("key", "")).rpartition("-")[0])
        return mapping.is_excluded(key)

    async def _sprints(self) -> AsyncIterator[Mapping[str, Any]]:
        seen: set[int] = set()
        for project in self._projects:
            async for board in self._paged("/rest/agile/1.0/board", {"projectKeyOrId": project}):
                if mapping.is_excluded((board.get("location") or {}).get("projectKey", "")):
                    continue
                async for sprint in self._paged(f"/rest/agile/1.0/board/{board['id']}/sprint", {}):
                    if sprint["id"] not in seen:
                        seen.add(sprint["id"])
                        yield sprint

    async def _paged(self, path: str, params: dict[str, Any]) -> AsyncIterator[Mapping[str, Any]]:
        start = 0
        while True:
            response = await self._client.get(
                path, params={**params, "startAt": start, "maxResults": PAGE_SIZE}
            )
            if response.status_code == 400:
                return  # board type without sprints (kanban)
            response.raise_for_status()
            body = response.json()
            values = body.get("values", [])
            for value in values:
                yield value
            start += len(values)
            if body.get("isLast", True) or not values:
                return
