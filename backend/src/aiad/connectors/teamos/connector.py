"""TeamOS (Notion) connector (REQ-005, REQ-057, REQ-077): read-only, pages shared with the app.

Entities: project and client (pages of the two configured databases) and document (metadata of
every page, for the index). Notion search returns only pages shared with the integration, so
an unshared page never reaches AIAD. A page is skipped before any record is built when it, or
any ancestor, is on the excluded list; an ancestor that cannot be read fails closed. The list is
loaded at the start of each run, so a page added to it takes effect on the next run. The cursor
is the Notion search cursor; an incremental run stops at pages edited before `since`.

Setup rules for the worker: send the header `Notion-Version: NOTION_VERSION` (2022-06-28, the
model where a page in a database has a `database_id` parent; newer versions use
`data_source_id`, which this code does not read). Connect the integration at a workspace-root
page, so every ancestor of a shared page stays readable (see docs/runbook.md).
"""

from collections.abc import AsyncIterator, Awaitable, Callable, Collection, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

import httpx
import structlog

from aiad.admin.excluded_pages import normalize_page_id
from aiad.connectors.teamos import mapping
from aiad.safe_text import MAX_TEAM_ROWS
from aiad.sync.access_check import AccessCheck, NotADatabaseError, Probe, run_probes
from aiad.sync.contract import ConnectorDescription, RawRecord, SyncPage, require_utc
from aiad.sync.http import SourceClient

logger = structlog.get_logger()

SOURCE = "notion"
NOTION_VERSION = "2022-06-28"
SEARCH = "/v1/search"
POST_ALLOWLIST = frozenset({SEARCH})
PAGE_SIZE = 100
INCREMENTAL_WINDOW = timedelta(days=2)
MAX_DEPTH = 10
MAX_LIVE_BLOCK_PAGES = 5
MAX_DATABASES = 500
MAX_TITLE_READS = 50
_PARENT_PATHS = {
    "page_id": "/v1/pages",
    "database_id": "/v1/databases",
    "block_id": "/v1/blocks",
}


def _is_page_answer(response: Any) -> bool:
    """True when Notion says the ID is a page (not the generic "pages and databases" 404)."""
    try:
        message = response.json().get("message", "")
    except (ValueError, AttributeError):
        return False
    return isinstance(message, str) and "is a page" in message.lower()


@dataclass
class _PageReads:
    """The block-read calls left for one page, and whether a read was denied (REQ-011)."""

    left: int = MAX_LIVE_BLOCK_PAGES
    denied: bool = False


@dataclass(frozen=True)
class DatabaseInfo:
    id: str
    title: str
    parent_title: str | None


@dataclass(frozen=True)
class DatabaseListing:
    databases: list[DatabaseInfo]
    truncated: bool
    skipped: int


DatabaseFailure = Literal["not_a_database", "not_readable", "excluded_page", "access_rejected"]


class TeamOsConnector:
    def __init__(
        self,
        client: SourceClient,
        load_excluded: Callable[[], Awaitable[Collection[str]]],
        *,
        projects_database_id: str,
        more_projects_database_ids: Collection[str] = (),
        client_key_database_id: str | None = None,
        clients_database_id: str | None = None,
        client_property: str = "Client",
        check_projects_database: bool = True,
    ) -> None:
        self._client = client
        self._load_excluded = load_excluded
        first = normalize_page_id(projects_database_id)
        # In order, each database once: the probes of the access test keep this order.
        self._projects_dbs = tuple(
            dict.fromkeys([first, *map(normalize_page_id, more_projects_database_ids)])
        )
        # One client name is one client in every projects database, so one ID builds all the keys.
        self._client_key_db = normalize_page_id(client_key_database_id or first)
        self._clients_db = normalize_page_id(clients_database_id) if clients_database_id else None
        self._client_property = client_property
        # False when the Admin configured no projects ID: the ID is a placeholder then.
        self._check_projects = check_projects_database
        self._client_names: dict[str, str] = {}
        self._excluded: frozenset[str] = frozenset()
        self._verdicts: dict[str, bool] = {}
        self._titles: dict[str, str | None] = {}

    def describe(self) -> ConnectorDescription:
        return ConnectorDescription(SOURCE, mapping.ALLOWLISTS)

    async def check_access(self) -> AccessCheck:
        """The search, then each configured database, one smallest read each (REQ-090)."""

        async def search() -> httpx.Response:
            body = {"filter": {"property": "object", "value": "page"}, "page_size": 1}
            return await self._client.request("POST", SEARCH, json=body)

        probes: list[tuple[str, Probe]] = [("pages", search)]
        if self._check_projects:
            for number, db in enumerate(self._projects_dbs, start=1):
                name = "the projects database" if number == 1 else f"projects database {number}"
                probes.append((name, self._database_probe(db)))
        if self._clients_db is not None:
            probes.append(("the clients database", self._database_probe(self._clients_db)))
        return await run_probes(probes)

    def _database_probe(self, database_id: str) -> Probe:
        async def probe() -> httpx.Response:
            response = await self._client.get(f"/v1/databases/{database_id}")
            if response.status_code in (400, 404) and _is_page_answer(response):
                raise NotADatabaseError
            return response

        return probe

    async def list_databases(self) -> DatabaseListing:
        """Databases the access can read, minus those under an excluded page (REQ-091, REQ-057).

        The exclusion check runs before any title is used. A parent title comes from the page
        the check already read, for the first MAX_TITLE_READS reads; nothing is stored.
        """
        await self._refresh()
        self._titles = {}
        found: list[DatabaseInfo] = []
        seen = skipped = 0
        token: str | None = None
        while True:
            body: dict[str, Any] = {
                "filter": {"property": "object", "value": "database"},
                "page_size": PAGE_SIZE,
            }
            if token:
                body["start_cursor"] = token
            response = await self._client.request("POST", SEARCH, json=body)
            response.raise_for_status()
            data = response.json()
            for database in data.get("results", []):
                if seen == MAX_DATABASES:
                    return DatabaseListing(_by_title(found), True, skipped)
                seen += 1
                info = await self._database_info(database)
                if info is None:
                    skipped += 1
                else:
                    found.append(info)
            token = data.get("next_cursor")
            if not data.get("has_more") or not token:
                return DatabaseListing(_by_title(found), False, skipped)

    async def _database_info(self, database: Mapping[str, Any]) -> DatabaseInfo | None:
        database_id = mapping.source_id(database.get("id"))
        gone = database.get("in_trash") or database.get("archived")
        if database_id is None or database.get("object") != "database" or gone:
            return None
        if await self._is_excluded(database):
            return None
        parent = database.get("parent")
        parent_id = (
            mapping.source_id(parent.get("page_id")) if isinstance(parent, Mapping) else None
        )
        title = mapping.plain_text(database.get("title")) or "Untitled"
        return DatabaseInfo(database_id, title, self._titles.get(parent_id or ""))

    async def read_database(self, database_id: str) -> DatabaseInfo | DatabaseFailure:
        """One database by ID for a pasted link; the ID comes from the link text only."""
        await self._refresh()
        self._titles = {}
        database_id = normalize_page_id(database_id)
        if database_id in self._excluded:
            return "excluded_page"
        response = await self._client.get(f"/v1/databases/{database_id}")
        if response.status_code in (400, 404) and _is_page_answer(response):
            return "not_a_database"
        if response.status_code == 401:
            return "access_rejected"
        if response.status_code in (400, 403, 404):
            return "not_readable"
        response.raise_for_status()
        database = response.json()
        if (
            database.get("object") != "database"
            or database.get("in_trash")
            or database.get("archived")
        ):
            return "not_readable"
        info = await self._database_info(database)
        return info if info is not None else "excluded_page"

    def backfill(self, cursor: str | None) -> AsyncIterator[SyncPage]:
        return self._run(cursor, since=None)

    def incremental(self, cursor: str | None, since: datetime | None) -> AsyncIterator[SyncPage]:
        start = require_utc(since) or datetime.now(UTC) - INCREMENTAL_WINDOW
        return self._run(cursor, since=start)

    async def reconcile(self) -> Mapping[str, frozenset[str]]:
        ids: dict[str, set[str]] = {name: set() for name in mapping.ALLOWLISTS}
        # Only IDs are needed: no block read (a failing page read must not stop the purge).
        async for page in self._run(None, since=None, read_sections=False):
            for record in page.records:
                ids[record.entity].add(record.source_id)
        return {name: frozenset(values) for name, values in ids.items()}

    async def live_lookup(self, kind: str, ref: str) -> Mapping[str, Any]:
        """Latest page text is fetched, never stored; excluded pages answer nothing."""
        page_id = mapping.source_id(ref)
        if kind != "page" or page_id is None:
            return {}
        await self._refresh()
        if page_id in self._excluded:
            return {}
        response = await self._client.get(f"/v1/pages/{page_id}")
        if response.status_code in (403, 404):
            return {}
        response.raise_for_status()
        page = response.json()
        # Notion answers 200 for a trashed page.
        if page.get("in_trash") or page.get("archived") or await self._is_excluded(page):
            return {}
        blocks, truncated = await self._read_blocks(page_id)
        lines = [self._block_text(b) for b in blocks]
        return {
            "title": mapping.title_of(page),
            "last_edited": page.get("last_edited_time"),
            "text": "\n".join(line for line in lines if line),
            "truncated": truncated,
        }

    async def _read_blocks(
        self,
        page_id: str,
        *,
        lenient: bool = False,
        max_blocks: int | None = None,
        reads: _PageReads | None = None,
        owner: str | None = None,
    ) -> tuple[list[Mapping[str, Any]], bool]:
        """The top-level blocks of a page, at most MAX_LIVE_BLOCK_PAGES pages; and a cut flag.

        Failure rule when `lenient` (the sync of a project page): 401 raises, so the run fails
        as for every other call. 403 or 404 means AIAD cannot read the page content anymore, so
        the result is no blocks (the sections become null, old text is not kept), the run
        continues and one warning holds the page ID only. Any other error (5xx, timeout, 429
        after the retries) raises and fails the run; the next run reads the page again.
        With `max_blocks` the read stops as soon as it holds that many blocks. The cut flag is set
        when more blocks or more pages remain. With `reads` every call is counted against the
        page budget and the read stops, cut, when it is used up; a 403 or 404 sets `reads.denied`.
        `owner` is the page ID that the warning names when `page_id` is a block of that page.
        """
        blocks: list[Mapping[str, Any]] = []
        cursor: str | None = None
        truncated = False
        for fetched in range(1, MAX_LIVE_BLOCK_PAGES + 1):
            if reads is not None:
                if reads.left <= 0:
                    return blocks, True
                reads.left -= 1
            params: dict[str, Any] = {"page_size": PAGE_SIZE}
            if cursor:
                params["start_cursor"] = cursor
            response = await self._client.get(f"/v1/blocks/{page_id}/children", params=params)
            if lenient and response.status_code in (403, 404):
                logger.warning("teamos_block_read_denied", page_id=owner or page_id)
                if reads is not None:
                    reads.denied = True
                return [], False
            response.raise_for_status()
            body = response.json()
            blocks.extend(body.get("results", []))
            cursor = body.get("next_cursor")
            if max_blocks is not None and len(blocks) >= max_blocks:
                cut = len(blocks) > max_blocks or bool(body.get("has_more"))
                return blocks[:max_blocks], cut
            if not body.get("has_more") or not cursor:
                break
            truncated = fetched == MAX_LIVE_BLOCK_PAGES
        return blocks, truncated

    async def _nested_blocks(
        self, page_id: str, blocks: list[Mapping[str, Any]], reads: _PageReads
    ) -> dict[str, list[Mapping[str, Any]]]:
        """One level of children of the list items in known sections (REQ-005, REQ-011).

        Each read counts against the page budget; when it is used up, or after a denied read,
        the lines read so far stay and no more calls are made.
        """
        children: dict[str, list[Mapping[str, Any]]] = {}
        for parent_id in mapping.nested_parents(blocks):
            if reads.left <= 0 or reads.denied:
                break
            nested, _ = await self._read_blocks(parent_id, lenient=True, reads=reads, owner=page_id)
            children[parent_id] = list(nested)
        return children

    async def _team_rows(self, blocks: list[Mapping[str, Any]]) -> list[dict[str, Any]] | None:
        """Rows of the first table after the heading "Team" (REQ-005); one more read sequence.

        The search stops at the next heading of the same or a higher level. A table without a
        header row is not read at all. A table the access cannot read gives None.
        """
        level: int | None = None
        for block in blocks:
            kind = str(block.get("type"))
            if kind in mapping.HEADINGS:
                depth = mapping.HEADINGS.index(kind)
                if level is not None and depth <= level:
                    return None
                body = block.get(kind)
                text = (
                    mapping.plain_text(body.get("rich_text")) if isinstance(body, Mapping) else ""
                )
                if level is None and " ".join((text or "").lower().split()) == "team":
                    level = depth
            elif level is not None and kind == "table":
                table_id = mapping.source_id(block.get("id"))
                body = block.get("table")
                header = isinstance(body, Mapping) and body.get("has_column_header") is True
                if table_id is None or not header:
                    return None
                # The header row and MAX_TEAM_ROWS rows; the API keeps no more.
                rows, _ = await self._read_blocks(
                    table_id, lenient=True, max_blocks=MAX_TEAM_ROWS + 1
                )
                return mapping.team_table(rows, True)
        return None

    @staticmethod
    def _block_text(block: Mapping[str, Any]) -> str:
        body = block.get(str(block.get("type")))
        parts = body.get("rich_text") if isinstance(body, Mapping) else None
        return mapping.plain_text(parts) or ""

    async def _refresh(self) -> None:
        loaded = await self._load_excluded()
        # An unparseable ID raises: a silent drop on the exclusion list would be unsafe.
        self._excluded = frozenset(normalize_page_id(raw) for raw in loaded)
        self._verdicts = {}

    async def _run(
        self, cursor: str | None, since: datetime | None, read_sections: bool = True
    ) -> AsyncIterator[SyncPage]:
        await self._refresh()
        self._client_names = {}
        token = cursor or None
        while True:
            body: dict[str, Any] = {
                "filter": {"property": "object", "value": "page"},
                "sort": {"direction": "descending", "timestamp": "last_edited_time"},
                "page_size": PAGE_SIZE,
            }
            if token:
                body["start_cursor"] = token
            response = await self._client.request("POST", SEARCH, json=body)
            response.raise_for_status()
            data = response.json()
            records: list[RawRecord] = []
            done = not data.get("has_more")
            for page in data.get("results", []):
                if since is not None and self._edited(page) < since:
                    done = True
                    break
                records.extend(await self._records(page, read_sections))
            token = None if done else data.get("next_cursor")
            yield SyncPage(records, token)
            if token is None:
                return

    @staticmethod
    def _edited(page: Mapping[str, Any]) -> datetime:
        raw = str(page.get("last_edited_time", "")).replace("Z", "+00:00")
        try:
            edited = datetime.fromisoformat(raw)
        except ValueError:
            return datetime.max.replace(tzinfo=UTC)  # unknown age: keep it
        return edited if edited.tzinfo else edited.replace(tzinfo=UTC)

    async def _records(
        self, page: Mapping[str, Any], read_sections: bool = True
    ) -> list[RawRecord]:
        page_id = mapping.source_id(page.get("id"))
        gone = page.get("in_trash") or page.get("archived")
        if page_id is None or page.get("object") != "page" or gone:
            return []
        # The exclusion check comes first: nothing below runs for an excluded page.
        if await self._is_excluded(page):
            return []
        parent = page.get("parent")
        database = (
            mapping.source_id(parent.get("database_id")) if isinstance(parent, Mapping) else None
        )
        kind = "page"
        records: list[RawRecord] = []
        if database in self._projects_dbs:
            kind = "project"
            # One block read per project page of a sync run; the page is not excluded (above).
            blocks: list[Mapping[str, Any]] = []
            children: dict[str, list[Mapping[str, Any]]] = {}
            if read_sections:
                reads = _PageReads()
                blocks = (await self._read_blocks(page_id, lenient=True, reads=reads))[0]
                children = await self._nested_blocks(page_id, blocks, reads)
            fields = mapping.map_project(
                page,
                self._excluded,
                self._client_property,
                mapping.page_sections(blocks, children),
                await self._team_rows(blocks),
            )
            records.extend(self._named_clients(fields))
            records.append(RawRecord(kind, page_id, fields))
        elif self._clients_db is not None and database == self._clients_db:
            kind = "client"
            records.append(RawRecord(kind, page_id, mapping.map_client(page)))
        records.append(RawRecord("document", page_id, mapping.map_document(page, kind)))
        return records

    def _named_clients(self, fields: dict[str, Any]) -> list[RawRecord]:
        """One client per distinct normalized name; the first-seen spelling is the display name."""
        names = fields.pop("client_names")
        records: list[RawRecord] = []
        for name in names:
            key = mapping.client_source_id(self._client_key_db, name)
            display = self._client_names.setdefault(key, name)
            fields["client_ids"].append(key)
            records.append(RawRecord("client", key, {"name": display}))
        return records

    async def _is_excluded(self, page: Mapping[str, Any]) -> bool:
        page_id = mapping.source_id(page.get("id"))
        if page_id is None or page_id in self._excluded:
            return True
        return await self._parent_excluded(page.get("parent"))

    async def _parent_excluded(self, parent: Any) -> bool:
        """Walk the ancestors; a page that cannot be verified counts as excluded (fail closed)."""
        trail: list[str] = []
        result = True
        for _ in range(MAX_DEPTH):
            kind = parent.get("type") if isinstance(parent, Mapping) else None
            if kind == "workspace":
                result = False
                break
            path = _PARENT_PATHS.get(str(kind))
            ref = (
                mapping.source_id(parent.get(kind))
                if path and isinstance(parent, Mapping)
                else None
            )
            if ref is None or ref in self._excluded:
                break
            if ref in self._verdicts:
                result = self._verdicts[ref]
                break
            trail.append(ref)
            response = await self._client.get(f"{path}/{ref}")
            if response.status_code in (403, 404):
                break
            response.raise_for_status()
            node = response.json()
            if kind == "page_id" and len(self._titles) < MAX_TITLE_READS:
                self._titles[ref] = mapping.title_of(node)
            parent = node.get("parent")
        for ref in trail:
            self._verdicts[ref] = result
        return result


def _by_title(found: list[DatabaseInfo]) -> list[DatabaseInfo]:
    return sorted(found, key=lambda d: (d.title.casefold(), d.id))
