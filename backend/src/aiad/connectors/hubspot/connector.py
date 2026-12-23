"""HubSpot connector (REQ-006, REQ-077): read-only, private app token.

Entities: owner, company, deal, deal_company (one record per deal-to-company link) and
pipeline_stage (one record per stage of a deal pipeline: names and display order only).
Contacts, notes, emails and activity history are never requested, so none can be stored; the
live lookup of that detail is a separate task. A run reads the deal pipelines, then owners, then
companies, then deals. The cursor is `<stage>:<after>` (`pipelines:`, `owners:`, `companies:`,
`deals:`); a resumed run continues at that stage. An incremental run reads companies and deals
through the read-only CRM search endpoints, filtered on last modified since `since` (default:
the last `INCREMENTAL_WINDOW`), and the pipelines and the owner list in full because they are
small and have no filter. The stage names are an extra: when HubSpot refuses the pipelines read
(403), the run goes on and the deals keep the stage ID. The reconcile then leaves the stages
out of its answer, so the stored stages are not taken as deleted. The idempotent upsert
absorbs the overlap. CRM search returns at most 10,000 results per query, so the incremental
search pages by ID (`hs_object_id` GT the last ID, never `after`) and its cursor is
`<stage>:<last_id>`.
"""

from collections.abc import AsyncIterator, Callable, Mapping
from datetime import UTC, datetime, timedelta
from typing import Any

import structlog

from aiad.connectors.hubspot import mapping
from aiad.sync.access_check import AccessCheck, Probe, run_probes
from aiad.sync.contract import ConnectorDescription, RawRecord, SyncPage, require_utc
from aiad.sync.http import SourceClient

logger = structlog.get_logger()

SOURCE = "hubspot"
PIPELINES = "/crm/v3/pipelines/deals"
OWNERS = "/crm/v3/owners"
COMPANIES = "/crm/v3/objects/companies"
DEALS = "/crm/v3/objects/deals"
POST_ALLOWLIST = frozenset({f"{COMPANIES}/search", f"{DEALS}/search"})
PAGE_SIZE = 100
INCREMENTAL_WINDOW = timedelta(days=2)
CONTACTS = "/crm/v3/objects/contacts"
LIVE_LIMIT = 10
_CONTACT_PROPERTIES = ("firstname", "lastname", "jobtitle", "email", "phone", "company")
_LIVE_KINDS: dict[str, tuple[tuple[str, tuple[str, ...]], ...]] = {
    "contact": (),
    "notes": (("notes", ("hs_timestamp", "hs_note_body")),),
    "emails": (("emails", ("hs_timestamp", "hs_email_subject", "hs_email_text")),),
    "activity": (
        ("meetings", ("hs_timestamp", "hs_meeting_title", "hs_meeting_body")),
        ("calls", ("hs_timestamp", "hs_call_title", "hs_call_body")),
    ),
}
_STAGES = ("pipelines", "owners", "companies", "deals")
_PATHS = {"pipelines": PIPELINES, "owners": OWNERS, "companies": COMPANIES, "deals": DEALS}
# The access test reads what the sync cannot do without; the stage names are an extra.
_PROBED = ("owners", "companies", "deals")


class HubSpotConnector:
    def __init__(
        self,
        client: SourceClient,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        oauth: bool = False,
    ) -> None:
        self._client = client
        self._clock = clock
        # A sign-in asks for the three sync scopes only; the lookup needs more (decision D6).
        self._oauth = oauth

    def describe(self) -> ConnectorDescription:
        return ConnectorDescription(SOURCE, mapping.ALLOWLISTS)

    async def check_access(self) -> AccessCheck:
        """One read of one record per entity type, on the path of the backfill (REQ-090)."""

        def probe(path: str) -> Probe:
            return lambda: self._client.get(path, params={"limit": 1})

        return await run_probes([(stage, probe(_PATHS[stage])) for stage in _PROBED])

    def backfill(self, cursor: str | None) -> AsyncIterator[SyncPage]:
        return self._run(cursor, since=None)

    def incremental(self, cursor: str | None, since: datetime | None) -> AsyncIterator[SyncPage]:
        start = require_utc(since) or self._clock() - INCREMENTAL_WINDOW
        return self._run(cursor, since=start)

    async def reconcile(self) -> Mapping[str, frozenset[str]]:
        """An entity that HubSpot refused to list is left out: it is not reconciled (REQ-009)."""
        ids: dict[str, set[str]] = {name: set() for name in mapping.ALLOWLISTS}
        refused: set[str] = set()
        async for page in self._run(None, since=None, refused=refused):
            for record in page.records:
                ids[record.entity].add(record.source_id)
        return {name: frozenset(values) for name, values in ids.items() if name not in refused}

    async def live_lookup(self, kind: str, ref: str) -> Mapping[str, Any]:
        """Fetch a contact, or the notes, emails or activity linked to it, on demand (REQ-039).

        `ref` is a contact ID. GET only; nothing is stored or logged. An OAuth access does not
        cover contacts, notes, emails, meetings and calls: it raises before any request.
        """
        if self._oauth:
            raise ValueError("lookup is not available with a sign-in access")
        if kind not in _LIVE_KINDS or not (ref.isascii() and ref.isdigit()):
            raise ValueError("unsupported lookup")
        if kind == "contact":
            response = await self._client.get(
                f"{CONTACTS}/{ref}", params={"properties": ",".join(_CONTACT_PROPERTIES)}
            )
            response.raise_for_status()
            props = response.json().get("properties") or {}
            return {name: props.get(name) for name in _CONTACT_PROPERTIES}
        items: list[dict[str, Any]] = []
        for object_type, properties in _LIVE_KINDS[kind]:
            items.extend(await self._linked(ref, object_type, properties))
        return {kind: items}

    async def _linked(
        self, contact_id: str, object_type: str, properties: tuple[str, ...]
    ) -> list[dict[str, Any]]:
        response = await self._client.get(
            f"/crm/v4/objects/contacts/{contact_id}/associations/{object_type}",
            params={"limit": LIVE_LIMIT},
        )
        if response.status_code == 404:
            return []
        response.raise_for_status()
        found: list[dict[str, Any]] = []
        for link in list(response.json().get("results", []))[:LIVE_LIMIT]:
            object_id = str(link.get("toObjectId", ""))
            if not (object_id.isascii() and object_id.isdigit()):
                continue
            item = await self._client.get(
                f"/crm/v3/objects/{object_type}/{object_id}",
                params={"properties": ",".join(properties)},
            )
            if item.status_code == 404:
                continue
            item.raise_for_status()
            props = item.json().get("properties") or {}
            found.append({name: props.get(name) for name in properties})
        return found

    async def _pipelines(self) -> list[Mapping[str, Any]] | None:
        """The deal pipelines with their stages; None when HubSpot refuses the read (403)."""
        response = await self._client.get(PIPELINES)
        if response.status_code == 403:
            logger.warning("hubspot_pipelines_refused")
            return None
        response.raise_for_status()
        return list(response.json().get("results", []))

    async def _run(
        self, cursor: str | None, since: datetime | None, refused: set[str] | None = None
    ) -> AsyncIterator[SyncPage]:
        """`refused` collects the entities that HubSpot did not let the run read."""
        stage, _, after = (cursor or "").partition(":")
        if stage not in _STAGES:
            stage, after = _STAGES[0], ""
        for name in _STAGES[_STAGES.index(stage) :]:
            token: str | None = after or None
            after = ""
            if name == "pipelines":
                pipelines = await self._pipelines()
                if pipelines is None and refused is not None:
                    refused.add("pipeline_stage")
                stages = [
                    RawRecord("pipeline_stage", stage_id, fields)
                    for row in pipelines or []
                    for stage_id, fields in mapping.pipeline_stages(row)
                ]
                yield SyncPage(stages, self._next(name, None))
                continue
            while True:
                rows, token = await self._fetch(name, token, since)
                listed = name == "owners" or since is None
                records = [r for row in rows for r in await self._records(name, row, listed)]
                yield SyncPage(records, self._next(name, token))
                if token is None:
                    break

    @staticmethod
    def _next(stage: str, token: str | None) -> str | None:
        if token is not None:
            return f"{stage}:{token}"
        later = _STAGES.index(stage) + 1
        return f"{_STAGES[later]}:" if later < len(_STAGES) else None

    async def _fetch(
        self, stage: str, token: str | None, since: datetime | None
    ) -> tuple[list[Mapping[str, Any]], str | None]:
        if stage == "owners" or since is None:
            params: dict[str, Any] = {"limit": PAGE_SIZE}
            if stage != "owners":
                params["properties"] = ",".join(_properties(stage))
            if stage == "deals":
                params["associations"] = "companies"
            if token:
                params["after"] = token
            response = await self._client.get(_PATHS[stage], params=params)
        else:
            stamp = str(int(since.timestamp() * 1000))
            body: dict[str, Any] = {
                "filterGroups": [
                    {
                        "filters": [
                            {
                                "propertyName": "hs_lastmodifieddate",
                                "operator": "GTE",
                                "value": stamp,
                            },
                            {
                                "propertyName": "hs_object_id",
                                "operator": "GT",
                                "value": token or "0",
                            },
                        ]
                    }
                ],
                "sorts": [{"propertyName": "hs_object_id", "direction": "ASCENDING"}],
                "properties": list(_properties(stage)),
                "limit": PAGE_SIZE,
            }
            response = await self._client.request("POST", f"{_PATHS[stage]}/search", json=body)
            response.raise_for_status()
            rows = list(response.json().get("results", []))
            # Paged by ID, never by `after`: search stops at 10,000 results per query.
            last = str(rows[-1].get("id", "")) if len(rows) >= PAGE_SIZE else ""
            return rows, last if last.isascii() and last.isdigit() else None
        response.raise_for_status()
        data = response.json()
        after = ((data.get("paging") or {}).get("next") or {}).get("after")
        return list(data.get("results", [])), str(after) if after else None

    async def _records(
        self, stage: str, row: Mapping[str, Any], listed: bool = True
    ) -> list[RawRecord]:
        source_id = str(row.get("id", ""))
        # A non-numeric id would go into the associations URL path, so skip it.
        if not (source_id.isascii() and source_id.isdigit()) or row.get("archived"):
            return []
        if stage == "owners":
            return [RawRecord("owner", source_id, mapping.map_owner(row))]
        if stage == "companies":
            return [RawRecord("company", source_id, mapping.map_company(row))]
        records = [RawRecord("deal", source_id, mapping.map_deal(row))]
        for company_id in await self._deal_companies(source_id, row, listed):
            link_id, fields = mapping.link(source_id, company_id)
            records.append(RawRecord("deal_company", link_id, fields))
        return records

    async def _deal_companies(
        self, deal_id: str, row: Mapping[str, Any], listed: bool
    ) -> list[str]:
        """List results carry the links (the key is absent for a deal with none); search
        results do not, so those are read per deal."""
        if listed:
            return list(mapping.company_ids(row.get("associations")))
        found: list[str] = []
        after: str | None = None
        while True:
            params: dict[str, Any] = {"limit": PAGE_SIZE}
            if after:
                params["after"] = after
            response = await self._client.get(
                f"/crm/v4/objects/deals/{deal_id}/associations/companies", params=params
            )
            if response.status_code == 404:
                return found
            response.raise_for_status()
            data = response.json()
            found.extend(mapping.company_ids(data.get("results")))
            after = ((data.get("paging") or {}).get("next") or {}).get("after")
            if not after:
                return found


def _properties(stage: str) -> tuple[str, ...]:
    if stage == "owners":
        return ()
    return mapping.COMPANY_PROPERTIES if stage == "companies" else mapping.DEAL_PROPERTIES
