"""Asana connector (REQ-098, REQ-001): read-only, personal access token or OAuth bearer.

Entities: `project` and `task`, with the field allow-list of `mapping`. Every request is a GET
to `app.asana.com` under `/api/1.0` and names its fields with `opt_fields`, so Asana returns no
field outside the allow-list. The access test reads `/workspaces` and calls no user endpoint:
the sign-in asks for no user scope. It keeps nothing of an answer except a workspace or
project ID in memory, for the next probe. The backfill and the incremental sync come with
AIAD-496; there is no live lookup (decision D1).
"""

import re
from collections.abc import AsyncIterator, Collection, Mapping
from datetime import datetime
from typing import Any

import httpx

from aiad.connectors.asana import mapping
from aiad.sync.access_check import AccessCheck, NotTestedError, run_probes
from aiad.sync.contract import ConnectorDescription, SyncPage
from aiad.sync.http import SourceClient

SOURCE = "asana"
API = "/api/1.0"
WORKSPACES = f"{API}/workspaces"
PROJECTS = f"{API}/projects"
TASKS = f"{API}/tasks"
_GID = re.compile(r"[0-9]+")


class AsanaConnector:
    def __init__(
        self,
        client: SourceClient,
        *,
        workspace_gid: str | None = None,
        projects: Collection[str] = (),
    ) -> None:
        self._client = client
        self._workspace_gid = workspace_gid
        self._projects = tuple(projects)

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

        An empty workspace passes: no task is read, so the result names projects only.
        """
        found: dict[str, str | None] = {"project": None}

        async def projects() -> httpx.Response:
            response = await self._get(WORKSPACES, ("gid",), limit=1)
            if not response.is_success:
                return response
            workspace = self._workspace_gid or self._first_gid(response)
            if workspace is None:
                raise NotTestedError
            response = await self._get(PROJECTS, ("gid",), workspace=workspace, limit=1)
            if response.is_success:
                found["project"] = self._first_gid(response)
            return response

        async def tasks() -> httpx.Response:
            project = self._projects[0] if self._projects else found["project"]
            if project is None:
                raise NotTestedError
            return await self._get(TASKS, ("gid",), project=project, limit=1)

        return await run_probes([("projects", projects), ("tasks", tasks)])

    def backfill(self, cursor: str | None) -> AsyncIterator[SyncPage]:
        raise NotImplementedError("the Asana backfill comes with AIAD-496")

    def incremental(self, cursor: str | None, since: datetime | None) -> AsyncIterator[SyncPage]:
        raise NotImplementedError("the Asana incremental sync comes with AIAD-496")

    async def reconcile(self) -> Mapping[str, frozenset[str]]:
        raise NotImplementedError("the Asana reconcile comes with AIAD-498")

    async def live_lookup(self, kind: str, ref: str) -> Mapping[str, Any]:
        raise ValueError("a live lookup is not available for Asana")
