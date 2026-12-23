"""Map HubSpot records (source `hubspot`) from one page into `core` (REQ-006, REQ-016, REQ-077).

Input passes the connector allowlist again, so an unfiltered payload cannot reach `core`. Upserts
are keyed on (tenant, source, source_id), so a re-run creates no duplicates. An owner becomes a
person with a `hubspot` identity; the `people.match` job then joins it to the person of another
source with the same email. An owner whose person has an identity of another source changes only
the email of its own identity, so HubSpot never renames a person of MOCO, Jira or Entra ID. A
person that only HubSpot knows follows HubSpot: its name and its email stay up to date.

The company of a deal is set at run end from the stored links (`link_deal_companies`), so a link
that HubSpot removed leaves `core` too. The name and the order of the stage of a deal are set at
run end too (`label_deal_stages`), from the stored pipeline stages. Runs in the worker session,
which carries the tenant context (RLS). Logs carry counts only.
"""

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

import structlog
from sqlalchemy import delete, or_, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.connectors.hubspot.connector import SOURCE
from aiad.connectors.hubspot.mapping import ALLOWLISTS
from aiad.model.core import Company, Deal, Person, PersonIdentity
from aiad.sync.contract import RawRecord
from aiad.sync.raw_writer import filter_payload

logger = structlog.get_logger()
_KEY = ["tenant_id", "source", "source_id"]
OPEN, WON, LOST = "open", "won", "lost"
# The closed stages of the default HubSpot pipeline, for a deal without the closed flags.
_CLOSED_STAGES = {"closedwon": WON, "closedlost": LOST}
# `core.deal.name` is NOT NULL, and a deal without a name still counts in the pipeline.
UNNAMED_DEAL = "Unnamed deal"
UNNAMED_OWNER = "HubSpot owner"
# numeric(14, 2) holds less than this.
_AMOUNT_LIMIT = Decimal("1e12")

Payload = Mapping[str, Any]

# The company of each deal is the linked company with the lowest ID; a deal without a stored
# link to a company in `core` has none. One statement for the tenant, so it is idempotent.
_LINK = text(
    "WITH link AS ("
    " SELECT DISTINCT ON (r.payload ->> 'deal_id') r.payload ->> 'deal_id' AS deal, c.id"
    " FROM raw.record r JOIN core.company c ON c.tenant_id = r.tenant_id"
    " AND c.source = r.source AND c.source_id = r.payload ->> 'company_id'"
    " WHERE r.tenant_id = :t AND r.source = :s AND r.entity = 'deal_company'"
    " ORDER BY r.payload ->> 'deal_id', length(c.source_id), c.source_id)"
    " UPDATE core.deal d SET company_id = link.id"
    " FROM core.deal own LEFT JOIN link ON link.deal = own.source_id"
    " WHERE own.id = d.id AND own.tenant_id = :t AND own.source = :s"
    " AND d.company_id IS DISTINCT FROM link.id"
)

# The name and the order of the stage of each deal, from the stored pipeline stages. With more
# than one pipeline the name starts with the pipeline name, so two stages with the same name
# stay apart. A deal whose stage is not stored, or is stored without a name, has no name: a
# screen then shows the stage ID. One statement, so it is idempotent.
_LABEL = text(
    "WITH stage AS ("
    " SELECT r.payload ->> 'pipeline_id' AS pipeline, r.payload ->> 'stage_id' AS stage,"
    " r.payload ->> 'pipeline_label' AS pipeline_label, r.payload ->> 'label' AS label,"
    " COALESCE(CAST(r.payload ->> 'pipeline_position' AS integer), 0) * 1000"
    " + COALESCE(CAST(r.payload ->> 'position' AS integer), 0) AS position"
    " FROM raw.record r"
    " WHERE r.tenant_id = :t AND r.source = :s AND r.entity = 'pipeline_stage'),"
    " named AS ("
    " SELECT pipeline, stage, position,"
    " CASE WHEN label IS NULL THEN NULL"
    " WHEN (SELECT count(DISTINCT pipeline) FROM stage) > 1"
    " THEN concat_ws(': ', pipeline_label, label) ELSE label END AS label"
    " FROM stage)"
    " UPDATE core.deal d SET stage_label = named.label, stage_position = named.position"
    " FROM core.deal own LEFT JOIN named"
    " ON named.pipeline = own.pipeline AND named.stage = own.stage"
    " WHERE own.id = d.id AND own.tenant_id = :t AND own.source = :s"
    " AND (d.stage_label IS DISTINCT FROM named.label"
    " OR d.stage_position IS DISTINCT FROM named.position)"
)


@dataclass
class CoreCounts:
    upserted: int = 0
    # Owners and companies without a name: the core columns are NOT NULL.
    skipped: int = 0


def _text(payload: Payload, field: str) -> str | None:
    value = payload.get(field)
    return (value.strip() or None) if isinstance(value, str) else None


def _flag(payload: Payload, field: str) -> bool | None:
    """HubSpot sends a boolean property as the text `true` or `false`."""
    value = payload.get(field)
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value.strip().lower() in ("true", "false"):
        return value.strip().lower() == "true"
    return None


def deal_status(payload: Payload) -> str:
    """`won`, `lost` or `open`, from the closed flags that HubSpot calculates for every pipeline.

    A payload without the flags (stored before AIAD-289) uses the stage names of the default
    pipeline, so a closed deal of a custom pipeline counts as open until its next sync.
    """
    if _flag(payload, "is_closed_won"):
        return WON
    closed = _flag(payload, "is_closed")
    if closed is None:
        return _CLOSED_STAGES.get((_text(payload, "stage") or "").lower(), OPEN)
    return LOST if closed else OPEN


def _amount(payload: Payload) -> Decimal | None:
    value = payload.get("amount")
    if value is None or isinstance(value, bool) or value == "":
        return None
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        return None
    return amount if amount.is_finite() and abs(amount) < _AMOUNT_LIMIT else None


def _day(payload: Payload, field: str) -> date | None:
    """The UTC day of a HubSpot time such as 2026-12-15T00:00:00.000Z; a bad value is unknown."""
    value = payload.get(field)
    if not isinstance(value, str):
        return None
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        return None
    return (moment.astimezone(UTC) if moment.tzinfo else moment).date()


async def _owner_person(session: AsyncSession, tenant_id: str, source_id: str) -> uuid.UUID | None:
    found = await session.execute(
        select(PersonIdentity.person_id).where(
            PersonIdentity.tenant_id == tenant_id,
            PersonIdentity.source == SOURCE,
            PersonIdentity.external_id == source_id,
        )
    )
    return found.scalar_one_or_none()


async def _refresh_person(
    session: AsyncSession,
    tenant_id: str,
    person_id: uuid.UUID,
    source_id: str,
    name: str | None,
    email: str | None,
) -> None:
    """Keep a person that only this owner stands for up to date: the email, and the name when
    HubSpot sends one (it replaces the placeholder of an owner that had no name). A person with
    another identity keeps both (REQ-018): an identity of another source, or a second HubSpot
    owner that the people matching merged by email, whose name would else change run by run."""
    other = await session.execute(
        select(PersonIdentity.person_id)
        .where(
            PersonIdentity.tenant_id == tenant_id,
            PersonIdentity.person_id == person_id,
            or_(PersonIdentity.source != SOURCE, PersonIdentity.external_id != source_id),
        )
        .limit(1)
    )
    if other.first() is not None:
        return
    values: dict[str, Any] = {"email": email}
    if name is not None:
        values["name"] = name
    await session.execute(
        update(Person).where(Person.tenant_id == tenant_id, Person.id == person_id).values(**values)
    )


async def _upsert_owner(
    session: AsyncSession, tenant_id: str, source_id: str, owner: Payload
) -> bool:
    """False when the owner is new and has no name and no email."""
    name, email = _text(owner, "name"), _text(owner, "email")
    person_id = await _owner_person(session, tenant_id, source_id)
    if person_id is not None:
        await session.execute(
            update(PersonIdentity)
            .where(
                PersonIdentity.tenant_id == tenant_id,
                PersonIdentity.source == SOURCE,
                PersonIdentity.external_id == source_id,
            )
            .values(email=email)
        )
        await _refresh_person(session, tenant_id, person_id, source_id, name, email)
        return True
    if name is None and email is None:
        return False
    created = await session.execute(
        insert(Person)
        # Never the email as the name: the chat model reads person names (architecture §9).
        .values(tenant_id=tenant_id, name=name or f"{UNNAMED_OWNER} {source_id}", email=email)
        .returning(Person.id)
    )
    new_id = created.scalar_one()
    won = await session.execute(
        insert(PersonIdentity)
        .values(
            tenant_id=tenant_id, person_id=new_id, source=SOURCE, external_id=source_id, email=email
        )
        .on_conflict_do_nothing()
        .returning(PersonIdentity.person_id)
    )
    if won.scalar_one_or_none() is None:
        # A concurrent run created the identity first: its person stays, ours goes.
        await session.execute(delete(Person).where(Person.id == new_id))
    return True


async def _upsert(
    session: AsyncSession, model: Any, rows: Sequence[dict[str, Any]], columns: Sequence[str]
) -> None:
    if not rows:
        return
    stmt = insert(model).values(list(rows))
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=_KEY, set_={c: getattr(stmt.excluded, c) for c in columns}
        )
    )


async def _people(session: AsyncSession, tenant_id: str, refs: set[str]) -> dict[str, uuid.UUID]:
    if not refs:
        return {}
    query = select(PersonIdentity.external_id, PersonIdentity.person_id).where(
        PersonIdentity.tenant_id == tenant_id,
        PersonIdentity.source == SOURCE,
        PersonIdentity.external_id.in_(refs),
    )
    return {k: v for k, v in (await session.execute(query)).all()}


async def map_hubspot(
    session: AsyncSession, tenant_id: str, records: Sequence[RawRecord]
) -> CoreCounts:
    """Write one page into core: owners, companies, then deals. Links and stage names wait for
    the run end."""
    # Keyed by source ID: the last record of a repeated key wins, as in write_raw.
    items: dict[str, dict[str, dict[str, Any]]] = {e: {} for e in ALLOWLISTS}
    for record in records:
        allowlist = ALLOWLISTS.get(record.entity)
        if allowlist is None:
            raise ValueError(f"hubspot does not map entity {record.entity!r}")
        items[record.entity][record.source_id] = filter_payload(allowlist, dict(record.payload))

    counts = CoreCounts()
    key = {"tenant_id": tenant_id, "source": SOURCE}

    for source_id, owner in items["owner"].items():
        if await _upsert_owner(session, tenant_id, source_id, owner):
            counts.upserted += 1
        else:
            counts.skipped += 1

    # A company without a name is known by its domain. `client_id` is left alone.
    company_rows = [
        {**key, "source_id": i, "name": name}
        for i, p in items["company"].items()
        if (name := _text(p, "name") or _text(p, "domain"))
    ]
    counts.skipped += len(items["company"]) - len(company_rows)
    await _upsert(session, Company, company_rows, ["name"])

    owners = {o for p in items["deal"].values() if (o := _text(p, "owner_id"))}
    people = await _people(session, tenant_id, owners)
    deal_rows = [
        {
            **key,
            "source_id": i,
            "name": _text(p, "name") or UNNAMED_DEAL,
            "pipeline": _text(p, "pipeline"),
            "stage": _text(p, "stage"),
            "status": deal_status(p),
            "amount": _amount(p),
            "close_date": _day(p, "close_date"),
            "owner_id": people.get(_text(p, "owner_id") or ""),
        }
        for i, p in items["deal"].items()
    ]
    deal_columns = ["name", "pipeline", "stage", "status", "amount", "close_date", "owner_id"]
    await _upsert(session, Deal, deal_rows, deal_columns)

    counts.upserted += len(company_rows) + len(deal_rows)
    if counts.skipped:
        logger.info("hubspot_records_skipped", skipped=counts.skipped)
    return counts


async def link_deal_companies(session: AsyncSession, tenant_id: str) -> int:
    """Set the company of every deal of the tenant from the stored links; once per run.

    Returns the number of deals whose company changed.
    """
    result = await session.execute(_LINK, {"t": tenant_id, "s": SOURCE})
    return int(result.rowcount)  # type: ignore[attr-defined]


async def label_deal_stages(session: AsyncSession, tenant_id: str) -> int:
    """Set the stage name and order of every deal of the tenant from the stored pipeline stages.

    Returns the number of deals that changed.
    """
    result = await session.execute(_LABEL, {"t": tenant_id, "s": SOURCE})
    return int(result.rowcount)  # type: ignore[attr-defined]


async def map_deferred_hubspot(session: AsyncSession, tenant_id: str) -> int:
    """The run-end step: the company and the stage name of each deal. Returns the changes."""
    linked = await link_deal_companies(session, tenant_id)
    return linked + await label_deal_stages(session, tenant_id)
