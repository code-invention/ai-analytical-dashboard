"""Jira Cloud connector (REQ-004, REQ-010, REQ-077): read-only, selected projects, never TAL.

Entities: issue, sprint, issue_status_change. The cursor of a backfill page is `issues:<token>`;
the first page of a run holds the sprints and its cursor is `issues:`. An incremental run reads
issues updated since `since` (default: the last `INCREMENTAL_MINUTES`) with a relative JQL clause
in minutes, because an absolute date would use the time zone of the API user. Its cursor is
`issues:<minutes>:<token>`, so a resumed run keeps the JQL its token belongs to. The idempotent
upsert absorbs the overlap.
"""

import re
from collections.abc import AsyncIterator, Callable, Iterable, Mapping, Sequence
from datetime import UTC, datetime, timedelta
from math import ceil
from typing import Any

import httpx

from aiad.connectors.jira import mapping
from aiad.sync.access_check import AccessCheck, NotTestedError, run_probes
from aiad.sync.contract import ConnectorDescription, RawRecord, SyncPage, require_utc
from aiad.sync.http import SourceClient

SOURCE = "jira"
INCREMENTAL_MINUTES = 120
DEFAULT_SPRINT_FIELD = "customfield_10020"
PAGE_SIZE = 100
MAX_COMMENT_PAGES = 20
MAX_HISTORY_ENTRIES = 500
# Pages of the changelog read to prove an issue was never in TAL; beyond it nothing is served.
MAX_CHANGELOG_PAGES = 20
# Extra issue fields each live lookup kind needs besides the project.
_LIVE_FIELDS = {
    "comments": "",
    "attachments": "attachment",
    "history": "",
    "links": "issuelinks",
}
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
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._client = client
        self._clock = clock
        self._projects = selected_projects(projects)
        self._sprint_field = sprint_field

    def describe(self) -> ConnectorDescription:
        return ConnectorDescription(SOURCE, mapping.ALLOWLISTS)

    async def check_access(self) -> AccessCheck:
        """One read of one record per entity type; no project selection is needed (REQ-090)."""

        keys: list[str] = []

        async def projects() -> httpx.Response:
            # TAL may come first, so read a few and keep the first other key.
            response = await self._client.get(
                "/rest/api/3/project/search", params={"maxResults": 50}
            )
            if response.is_success:
                values = response.json().get("values") or []
                keys.extend(str(v["key"]) for v in values if not mapping.is_excluded(str(v["key"])))
            return response

        async def issues() -> httpx.Response:
            # One project the account sees, never TAL (REQ-004); none yet means not tested.
            if not keys:
                raise NotTestedError
            params = {
                "jql": f'project = "{keys[0]}" ORDER BY id ASC',
                "fields": "key",
                "maxResults": 1,
            }
            return await self._client.get("/rest/api/3/search/jql", params=params)

        return await run_probes([("projects", projects), ("issues", issues)])

    async def list_projects(self) -> list[tuple[str, str]]:
        """(key, name) of every project the account sees, for the Admin selection (REQ-010)."""
        return [
            (str(p["key"]), str(p.get("name", p["key"])))
            async for p in self._paged("/rest/api/3/project/search", {})
        ]

    def backfill(self, cursor: str | None) -> AsyncIterator[SyncPage]:
        return self._run(cursor, incremental=False, since=None)

    def incremental(self, cursor: str | None, since: datetime | None) -> AsyncIterator[SyncPage]:
        return self._run(cursor, incremental=True, since=require_utc(since))

    async def reconcile(self) -> Mapping[str, frozenset[str]]:
        if not self._projects:
            return {name: frozenset() for name in mapping.ALLOWLISTS}
        issues: set[str] = set()
        changes: set[str] = set()
        async for page, _ in self._issue_pages(None, None, "key,project", expand=True):
            for raw in page:
                issues.add(str(raw["id"]))
                full = await self._with_full_changelog(raw)
                changes.update(source_id for source_id, _ in mapping.status_changes(full))
        sprints = {str(s["id"]) async for s in self._sprints()}
        return {
            "issue": frozenset(issues),
            "sprint": frozenset(sprints),
            "issue_status_change": frozenset(changes),
        }

    async def live_lookup(self, kind: str, ref: str) -> Mapping[str, Any]:
        """Comments, attachments list, history and links are fetched, never stored.

        Only selected, non-TAL projects answer; links to TAL issues are dropped.
        """
        match = _ISSUE_KEY.fullmatch(ref)
        if kind not in _LIVE_FIELDS or match is None or match[1] not in self._projects:
            return {}
        # Jira resolves old keys of moved issues, so check the current project first.
        # Only the project is requested until it passes: no detail of a TAL issue is fetched.
        issue = await self._client.get(f"/rest/api/3/issue/{ref}", params={"fields": "project"})
        issue.raise_for_status()
        project = str(((issue.json().get("fields") or {}).get("project") or {}).get("key", ""))
        if mapping.is_excluded(project) or project.strip().upper() not in self._projects:
            return {}
        fields: Mapping[str, Any] = {}
        if _LIVE_FIELDS[kind]:
            detail = await self._client.get(
                f"/rest/api/3/issue/{ref}", params={"fields": _LIVE_FIELDS[kind]}
            )
            detail.raise_for_status()
            fields = detail.json().get("fields") or {}
        if kind == "links":
            links = (
                mapping.map_link(link, self._projects) for link in fields.get("issuelinks") or []
            )
            return {"links": [link for link in links if link is not None]}
        # History, comments and attachments: nothing unless the whole changelog shows an issue
        # that was never in TAL or an unselected project (Tech Lead decision, fail closed).
        changelog = await self._clean_changelog(ref)
        if changelog is None:
            return {}
        if kind == "history":
            mapped = (
                mapping.map_history(e, self._projects) for e in changelog[-MAX_HISTORY_ENTRIES:]
            )
            return {"history": [e for e in mapped if e["items"]]}
        if kind == "attachments":
            return {
                "attachments": [mapping.map_attachment(a) for a in fields.get("attachment") or []]
            }
        return {"comments": await self._live_comments(ref)}

    async def _clean_changelog(self, ref: str) -> list[Mapping[str, Any]] | None:
        """The whole changelog, or None when it cannot be read fully within the page cap or the
        issue was ever in TAL or in a project that is not selected."""
        path = f"/rest/api/3/issue/{ref}/changelog"
        entries: list[Mapping[str, Any]] = []
        total: int | None = None
        for _ in range(MAX_CHANGELOG_PAGES):
            response = await self._client.get(
                path, params={"startAt": len(entries), "maxResults": PAGE_SIZE}
            )
            response.raise_for_status()
            body = response.json()
            try:
                total = int(body.get("total"))
            except (TypeError, ValueError):
                return None
            values = body.get("values") or []
            if not values:
                break
            entries.extend(values)
            if len(entries) >= total:
                break
        if total is None or len(entries) != total:
            return None
        if any(mapping.history_moved_in(e, self._projects) for e in entries):
            return None
        return entries

    async def _live_comments(self, ref: str) -> list[dict[str, Any]]:
        comments: list[Mapping[str, Any]] = []
        for _ in range(MAX_COMMENT_PAGES):
            response = await self._client.get(
                f"/rest/api/3/issue/{ref}/comment",
                params={"startAt": len(comments), "maxResults": PAGE_SIZE},
            )
            response.raise_for_status()
            body = response.json()
            values = body.get("comments", [])
            comments.extend(values)
            if not values or len(comments) >= int(body.get("total") or 0):
                break
        return [mapping.map_comment(c) for c in comments]

    def _jql(self, since: str | None) -> str:
        projects = ", ".join(f'"{p}"' for p in self._projects)
        clause = f" AND updated >= {since}" if since else ""
        return f"project in ({projects}){clause} ORDER BY id ASC"

    async def _run(
        self, cursor: str | None, *, incremental: bool, since: datetime | None
    ) -> AsyncIterator[SyncPage]:
        if not self._projects:
            yield SyncPage([], None)
            return
        resume = cursor is not None and cursor.startswith(_CURSOR)
        token = cursor[len(_CURSOR) :] if resume and cursor else None
        minutes: int | None = None
        if incremental:
            # Fixed once per run: the page token belongs to the JQL that produced it.
            minutes, token = self._incremental_window(token, since)
        if not resume:
            sprints = [
                RawRecord("sprint", str(s["id"]), mapping.map_sprint(s))
                async for s in self._sprints()
            ]
            yield SyncPage(sprints, _CURSOR)
        clause = None if minutes is None else f"-{minutes}m"
        async for page_issues, next_token in self._issue_pages(
            token, clause, self._fields(), expand=True
        ):
            records: list[RawRecord] = []
            for raw in page_issues:
                records.append(self._issue_record(raw))
                full = await self._with_full_changelog(raw)
                records.extend(
                    RawRecord("issue_status_change", source_id, fields)
                    for source_id, fields in mapping.status_changes(full)
                )
            prefix = _CURSOR if minutes is None else f"{_CURSOR}{minutes}:"
            yield SyncPage(records, None if next_token is None else f"{prefix}{next_token}")

    def _incremental_window(
        self, stored: str | None, since: datetime | None
    ) -> tuple[int, str | None]:
        """Minutes back and the page token to use. A stored window is kept while it reaches
        `since`; an old cursor without one, or a window that no longer reaches, starts again."""
        now = self._clock()
        fresh = INCREMENTAL_MINUTES
        if since is not None:
            fresh = max(1, ceil((now - since).total_seconds() / 60))
        minutes, _, token = (stored or "").partition(":")
        if minutes.isascii() and minutes.isdigit() and token:
            kept = int(minutes)
            if since is None or now - timedelta(minutes=kept) <= since:
                return kept, token
        return fresh, None

    async def _with_full_changelog(self, raw: Mapping[str, Any]) -> Mapping[str, Any]:
        """Search results cap the embedded changelog; page the rest and merge by history id."""
        log = raw.get("changelog") or {}
        histories: list[Mapping[str, Any]] = list(log.get("histories") or [])
        total = int(log.get("total") or 0)
        if total <= len(histories):
            return raw
        seen = {h.get("id") for h in histories}
        start = 0
        while start < total:
            response = await self._client.get(
                f"/rest/api/3/issue/{raw['id']}/changelog",
                params={"startAt": start, "maxResults": PAGE_SIZE},
            )
            response.raise_for_status()
            values = response.json().get("values", [])
            if not values:
                break
            histories.extend(h for h in values if h.get("id") not in seen)
            seen.update(h.get("id") for h in values)
            start += len(values)
        return {**raw, "changelog": {**log, "histories": histories}}

    def _issue_record(self, raw: Mapping[str, Any]) -> RawRecord:
        return RawRecord("issue", str(raw["id"]), mapping.map_issue(raw, self._sprint_field))

    def _fields(self) -> str:
        names = "project,issuetype,status,priority,assignee,created,updated,resolutiondate,parent"
        return f"{names},{self._sprint_field}"

    async def _issue_pages(
        self, token: str | None, since: str | None, fields: str, *, expand: bool
    ) -> AsyncIterator[tuple[list[Mapping[str, Any]], str | None]]:
        while True:
            params: dict[str, Any] = {
                "jql": self._jql(since),
                "fields": fields,
                "maxResults": PAGE_SIZE,
            }
            if expand:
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
        in_tal: dict[int, bool] = {}
        for project in self._projects:
            async for board in self._paged("/rest/agile/1.0/board", {"projectKeyOrId": project}):
                tal_board = mapping.is_excluded((board.get("location") or {}).get("projectKey", ""))
                in_tal[board["id"]] = tal_board
                if tal_board:
                    continue
                sprint_path = f"/rest/agile/1.0/board/{board['id']}/sprint"
                async for sprint in self._paged(sprint_path, {}, tolerate_400=True):
                    if sprint["id"] in seen:
                        continue
                    seen.add(sprint["id"])
                    # A board filter can span projects; drop sprints that belong to a TAL board.
                    origin = sprint.get("originBoardId")
                    if origin is None:
                        yield sprint
                        continue
                    if origin not in in_tal:
                        in_tal[origin] = await self._board_is_tal(origin)
                    if not in_tal[origin]:
                        yield sprint

    async def _board_is_tal(self, board_id: int) -> bool:
        response = await self._client.get(f"/rest/agile/1.0/board/{board_id}")
        if response.status_code in (403, 404):
            return True  # cannot verify, so fail closed and drop the sprint
        response.raise_for_status()
        location = response.json().get("location") or {}
        return mapping.is_excluded(str(location.get("projectKey", "")))

    async def _paged(
        self, path: str, params: dict[str, Any], *, tolerate_400: bool = False
    ) -> AsyncIterator[Mapping[str, Any]]:
        start = 0
        while True:
            response = await self._client.get(
                path, params={**params, "startAt": start, "maxResults": PAGE_SIZE}
            )
            if tolerate_400 and response.status_code == 400:
                return  # board type without sprints (kanban)
            response.raise_for_status()
            body = response.json()
            values = body.get("values", [])
            for value in values:
                yield value
            start += len(values)
            if body.get("isLast", True) or not values:
                return
