"""Asana connector (REQ-098, REQ-001): read-only, personal access token or OAuth bearer.

Entities: `project` and `task`, with the field allow-list of `mapping`. Every request is a GET
to `app.asana.com` under `/api/1.0` and names its fields with `opt_fields`, so Asana returns no
field outside the allow-list. The access test reads `/workspaces` and calls no user endpoint:
the sign-in asks for no user scope. It keeps nothing of an answer except a workspace or
project ID in memory, for the next probe. There is no live lookup (decision D1).

Sync (REQ-098, REQ-007, REQ-008): one project after the other, in the order of the config. The
cursor is `<project gid>:<offset token>`; an empty token means the first page of that project,
whose page also carries the project record (a resume with a token does not read the project
again). Asana refuses an expired offset token with a 400: the project then starts again from
its first page, and the idempotent upsert absorbs the overlap. A backfill reads tasks with
`completed_since` = 24 months ago (every open task and each task completed in the window); an
incremental run reads the project again first, then its tasks with `modified_since`.

A project that Asana deleted (404) is skipped by a sync run, so it cannot fail the run for the
projects after it. The reconciliation does not list it, so the guarded purge removes its record
and the tasks that are in no other selected project (REQ-009). A 403 is not "deleted": the access
to the project can come back, so a 403 fails the run and the reconciliation, and nothing is
removed. A run also fails when Asana returns none of the selected projects.
"""

import re
from collections.abc import AsyncIterator, Callable, Collection, Mapping
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import structlog

from aiad.connectors.asana import mapping
from aiad.sync.access_check import AccessCheck, NotTestedError, run_probes
from aiad.sync.contract import ConnectorDescription, RawRecord, SyncPage, require_utc
from aiad.sync.http import SourceClient

SOURCE = "asana"
API = "/api/1.0"
WORKSPACES = f"{API}/workspaces"
PROJECTS = f"{API}/projects"
TASKS = f"{API}/tasks"
_GID = re.compile(r"[0-9]+")
PAGE_SIZE = 100
MAX_LIST_PAGES = 20  # 2000 rows: more is not a list an Admin can choose from
BACKFILL_MONTHS = 24
INCREMENTAL_WINDOW = timedelta(hours=2)
GONE = (404,)  # Asana deleted the project; a 403 (no access) fails the run and purges nothing

logger = structlog.get_logger()


class NoProjectLeftError(Exception):
    """Asana returns none of the selected projects: the run must not end as a success."""


class AsanaConnector:
    def __init__(
        self,
        client: SourceClient,
        *,
        workspace_gid: str | None = None,
        projects: Collection[str] = (),
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._client = client
        self._clock = clock
        self._workspace_gid = workspace_gid
        self._projects = tuple(dict.fromkeys(projects))
        if not all(_GID.fullmatch(gid) for gid in self._projects):
            raise ValueError("invalid Asana project gid")

    def describe(self) -> ConnectorDescription:
        return ConnectorDescription(SOURCE, mapping.ALLOWLISTS)

    async def _get(self, path: str, opt_fields: tuple[str, ...], **params: Any) -> httpx.Response:
        return await self._client.get(path, params={**params, "opt_fields": ",".join(opt_fields)})

    @staticmethod
    def _first_gid(response: httpx.Response) -> str | None:
        data = response.json().get("data")
        gid = data[0].get("gid") if isinstance(data, list) and data else None
        return str(gid) if gid is not None and _GID.fullmatch(str(gid)) else None

    async def check_access(self) -> AccessCheck:
        """`GET /workspaces`, then one project and one task (REQ-090).

        The project and the task are read with the fields of the sync, so a field that the
        access cannot read fails the test and not the first import (AIAD-527). The task read
        is the task request of the first import, with one row (AIAD-539). An empty workspace
        passes: no task is read, so the result names projects only.
        """
        found: dict[str, str | None] = {"project": None}

        async def projects() -> httpx.Response:
            response = await self._get(WORKSPACES, ("gid",), limit=1)
            if not response.is_success:
                return response
            workspace = self._workspace_gid or self._first_gid(response)
            if workspace is None:
                raise NotTestedError
            response = await self._get(
                PROJECTS, mapping.PROJECT_OPT_FIELDS, workspace=workspace, limit=1
            )
            if response.is_success:
                found["project"] = self._first_gid(response)
            return response

        async def tasks() -> httpx.Response:
            project = self._projects[0] if self._projects else found["project"]
            if project is None:
                raise NotTestedError
            since = _stamp(_months_back(self._clock(), BACKFILL_MONTHS))
            return await self._get(
                TASKS, mapping.TASK_OPT_FIELDS, project=project, limit=1, completed_since=since
            )

        return await run_probes([("projects", projects), ("tasks", tasks)])

    async def _listing(
        self, path: str, opt_fields: tuple[str, ...], *, complete: bool = False, **params: Any
    ) -> list[dict[str, Any]]:
        """Every page of a list; only the named fields come back.

        The Admin lists stop at `MAX_LIST_PAGES`. A `complete` list (the reconciliation) never
        stops early: a cut list would read as "deleted" for the rows after the cut.
        """
        rows: list[dict[str, Any]] = []
        offset = ""
        seen: set[str] = set()
        while complete or len(seen) < MAX_LIST_PAGES:
            response = await self._get(
                path, opt_fields, limit=PAGE_SIZE, **params, **_offset(offset)
            )
            response.raise_for_status()
            body = response.json()
            rows.extend(
                row for row in body.get("data") or [] if _GID.fullmatch(str(row.get("gid")))
            )
            offset = str((body.get("next_page") or {}).get("offset") or "")
            if not offset:
                break
            if offset in seen:
                raise RuntimeError("Asana repeated an offset token")
            seen.add(offset)
        return rows

    async def list_workspaces(self) -> list[tuple[str, str]]:
        """(gid, name) of each workspace of the account, for the Admin selection (REQ-098)."""
        rows = await self._listing(WORKSPACES, ("gid", "name"))
        return [(str(r["gid"]), str(r.get("name") or r["gid"])) for r in rows]

    async def list_projects(self, workspace: str) -> list[tuple[str, str]]:
        """(gid, name) of each project in a workspace that is not archived (REQ-098, REQ-091)."""
        if not _GID.fullmatch(workspace):
            raise ValueError("invalid Asana workspace gid")
        rows = await self._listing(
            PROJECTS, ("gid", "name", "archived"), workspace=workspace, archived="false"
        )
        return [
            (str(r["gid"]), str(r.get("name") or r["gid"])) for r in rows if not r.get("archived")
        ]

    def backfill(self, cursor: str | None) -> AsyncIterator[SyncPage]:
        since = _months_back(self._clock(), BACKFILL_MONTHS)
        return self._run(cursor, "completed_since", since)

    def incremental(self, cursor: str | None, since: datetime | None) -> AsyncIterator[SyncPage]:
        start = require_utc(since) or self._clock() - INCREMENTAL_WINDOW
        return self._run(cursor, "modified_since", start)

    def _position(self, cursor: str | None) -> tuple[int, str]:
        """Index of the project and the offset token; a project no longer selected restarts."""
        if cursor is None:
            return 0, ""
        gid, sep, token = cursor.partition(":")
        if not sep or not _GID.fullmatch(gid):
            raise ValueError("invalid cursor")
        return (self._projects.index(gid), token) if gid in self._projects else (0, "")

    async def _run(
        self, cursor: str | None, window_param: str, since: datetime
    ) -> AsyncIterator[SyncPage]:
        if not self._projects:
            yield SyncPage([], None)
            return
        stamp = _stamp(since)
        first, token = self._position(cursor)
        skipped = 0
        for index in range(first, len(self._projects)):
            gid = self._projects[index]
            last = index + 1 == len(self._projects)
            after = None if last else f"{self._projects[index + 1]}:"
            records: list[RawRecord] = []
            if not token:
                project = await self._project_record(gid)
                if project is None:
                    skipped += 1
                    if not last:
                        continue  # no page: the cursor does not move past a skipped project
                    if skipped == len(self._projects):
                        raise NoProjectLeftError
                    yield SyncPage([], None)
                    break
                records.append(project)
            restarted = False
            while True:
                params = {"project": gid, "limit": PAGE_SIZE, window_param: stamp}
                response = await self._get(
                    TASKS, mapping.TASK_OPT_FIELDS, **params, **_offset(token)
                )
                if response.status_code == 400 and token and not restarted:
                    # An expired offset token: read the project again from its first page.
                    token, restarted = "", True
                    continue
                if response.status_code in GONE:
                    break  # the project went while the run read it; the reconcile removes it
                response.raise_for_status()
                body = response.json()
                records.extend(
                    RawRecord("task", str(raw["gid"]), mapping.map_task(raw, self._projects))
                    for raw in body.get("data") or []
                )
                offset = (body.get("next_page") or {}).get("offset")
                if offset:
                    yield SyncPage(records, f"{gid}:{offset}")
                    records, token = [], str(offset)
                    continue
                break
            yield SyncPage(records, after)
            token = ""
        if skipped:
            logger.warning("asana_projects_skipped", count=skipped)  # the count only, no ID

    async def _project_record(self, gid: str) -> RawRecord | None:
        """The project record, or None when Asana no longer returns the project."""
        response = await self._get(f"{PROJECTS}/{gid}", mapping.PROJECT_OPT_FIELDS)
        if response.status_code in GONE:
            return None
        response.raise_for_status()
        return RawRecord("project", gid, mapping.map_project(response.json().get("data") or {}))

    async def reconcile(self) -> Mapping[str, frozenset[str]]:
        """The selected projects that Asana still returns, and the tasks in them (REQ-009).

        A deselected project is not in the config, so it is not listed; a deleted project (404)
        is not listed either. Their tasks are listed only through another project. A 403 fails
        the listing, so a pause in the access removes nothing.
        """
        projects: set[str] = set()
        tasks: set[str] = set()
        for gid in self._projects:
            response = await self._get(f"{PROJECTS}/{gid}", ("gid",))
            if response.status_code in GONE:
                continue
            response.raise_for_status()
            projects.add(gid)
            rows = await self._listing(TASKS, ("gid",), complete=True, project=gid)
            tasks.update(str(row["gid"]) for row in rows)
        return {"project": frozenset(projects), "task": frozenset(tasks)}

    async def live_lookup(self, kind: str, ref: str) -> Mapping[str, Any]:
        raise ValueError("a live lookup is not available for Asana")


def _offset(token: str) -> dict[str, str]:
    return {"offset": token} if token else {}


def _stamp(since: datetime) -> str:
    return since.strftime("%Y-%m-%dT%H:%M:%SZ")


def _months_back(now: datetime, months: int) -> datetime:
    total = now.year * 12 + now.month - 1 - months
    year, month = divmod(total, 12)
    for day in (now.day, 28):  # 29 to 31 of a shorter month clamp to 28
        try:
            return now.replace(year=year, month=month + 1, day=day)
        except ValueError:
            continue
    raise AssertionError("unreachable")
