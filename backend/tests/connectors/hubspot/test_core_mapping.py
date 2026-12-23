"""HubSpot raw-to-core mapping on synthetic pages, on the tenant session (RLS)."""

# ruff: noqa: F811

from collections.abc import Iterator, Sequence
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.connectors.hubspot import mapping
from aiad.connectors.hubspot.core_mapping import (
    UNNAMED_DEAL,
    _amount,
    _day,
    deal_status,
    label_deal_stages,
    link_deal_companies,
    map_deferred_hubspot,
    map_hubspot,
)
from aiad.sync.contract import ConnectorDescription, RawRecord
from aiad.sync.hooks import HOOKS, MATCH_SOURCES
from aiad.sync.raw_writer import write_raw
from aiad.tenancy.worker import run_job
from db.conftest import migrated_url, owner_url  # noqa: F401
from sync.conftest import TENANT, worker_engine  # noqa: F401

DESCRIPTION = ConnectorDescription("hubspot", mapping.ALLOWLISTS)
EMAIL = "owner@example.test"


def _owner(
    source_id: str = "501", name: str | None = "Synthetic Owner", email: str | None = EMAIL
) -> RawRecord:
    return RawRecord("owner", source_id, {"name": name, "email": email, "archived": False})


def _company(
    source_id: str, name: str | None = "Synthetic Co", domain: str | None = None
) -> RawRecord:
    payload = {"name": name, "domain": domain, "industry": "SOFTWARE", "updated": None}
    return RawRecord("company", source_id, payload)


def _deal(source_id: str, **extra: Any) -> RawRecord:
    payload = {
        "name": "Synthetic Deal",
        "pipeline": "default",
        "stage": "proposal",
        "amount": "12000.50",
        "close_date": "2026-12-15T00:00:00.000Z",
        "owner_id": "501",
        "is_closed": "false",
        "is_closed_won": "false",
        "updated": None,
        **extra,
    }
    return RawRecord("deal", source_id, payload)


def _link(deal_id: str, company_id: str) -> RawRecord:
    source_id, fields = mapping.link(deal_id, company_id)
    return RawRecord("deal_company", source_id, fields)


def _stage(
    pipeline: str,
    stage: str,
    label: str | None,
    position: int | None,
    pipeline_label: str | None = "Sales",
    pipeline_position: int | None = 0,
) -> RawRecord:
    fields = {
        "pipeline_id": pipeline,
        "pipeline_label": pipeline_label,
        "pipeline_position": pipeline_position,
        "stage_id": stage,
        "label": label,
        "position": position,
    }
    return RawRecord("pipeline_stage", f"{pipeline}:{stage}", fields)


@pytest.fixture(autouse=True)
def _clean(migrated_url: str) -> Iterator[None]:
    def wipe() -> None:
        engine = create_engine(migrated_url)
        with engine.begin() as conn:
            for table in ("core.deal", "core.company"):
                conn.execute(text(f"DELETE FROM {table} WHERE tenant_id = :t"), {"t": TENANT})  # noqa: S608
            # Every identity of a person with a HubSpot identity, so the person can go too.
            people = conn.execute(
                text(
                    "DELETE FROM core.person_identity WHERE tenant_id = :t AND person_id IN"
                    " (SELECT person_id FROM core.person_identity WHERE tenant_id = :t"
                    " AND source = 'hubspot') RETURNING person_id"
                ),
                {"t": TENANT},
            ).scalars()
            conn.execute(
                text("DELETE FROM core.person WHERE tenant_id = :t AND id = ANY(:ids)"),
                {"t": TENANT, "ids": list(people)},
            )
            conn.execute(
                text("DELETE FROM raw.record WHERE tenant_id = :t AND source = 'hubspot'"),
                {"t": TENANT},
            )
        engine.dispose()

    wipe()
    yield
    wipe()


async def _page(engine: AsyncEngine, records: Sequence[RawRecord]) -> Any:
    async def job(session: AsyncSession) -> Any:
        await write_raw(session, TENANT, DESCRIPTION, records)
        return await map_hubspot(session, TENANT, records)

    return await run_job(engine, TENANT, job)


async def _end(engine: AsyncEngine) -> int:
    return await run_job(engine, TENANT, lambda s: link_deal_companies(s, TENANT))


async def _label(engine: AsyncEngine) -> int:
    return await run_job(engine, TENANT, lambda s: label_deal_stages(s, TENANT))


OWNER_PERSON = (
    "SELECT p.name, p.email, i.email FROM core.person_identity i JOIN core.person p"
    " ON p.id = i.person_id WHERE i.tenant_id = :t AND i.source = 'hubspot'"
)
STAGE_OF = (
    "SELECT source_id, stage_label, stage_position FROM core.deal"
    " WHERE tenant_id = :t ORDER BY source_id"
)


def _rows(url: str, sql: str, **params: Any) -> list[Any]:
    engine = create_engine(url)
    with engine.connect() as conn:
        found = [tuple(r) for r in conn.execute(text(sql), {"t": TENANT, **params})]
    engine.dispose()
    return found


DEALS = (
    "SELECT d.source_id, d.name, d.pipeline, d.stage, d.status, d.amount, d.close_date,"
    " c.source_id, p.name FROM core.deal d"
    " LEFT JOIN core.company c ON c.id = d.company_id LEFT JOIN core.person p ON p.id = d.owner_id"
    " WHERE d.tenant_id = :t ORDER BY d.source_id"
)
COMPANY_OF = (
    "SELECT d.source_id, c.source_id FROM core.deal d LEFT JOIN core.company c"
    " ON c.id = d.company_id WHERE d.tenant_id = :t ORDER BY d.source_id"
)


@pytest.mark.req("REQ-006")
@pytest.mark.parametrize(
    ("payload", "status"),
    [
        ({"is_closed": "false", "is_closed_won": "false", "stage": "proposal"}, "open"),
        ({"is_closed": "true", "is_closed_won": "true", "stage": "1234"}, "won"),
        ({"is_closed": "true", "is_closed_won": "false", "stage": "1235"}, "lost"),
        ({"is_closed": True, "is_closed_won": False}, "lost"),
        # A payload stored before the flags: the stage names of the default pipeline decide.
        ({"stage": "closedwon"}, "won"),
        ({"stage": "ClosedLost"}, "lost"),
        ({"stage": "1234"}, "open"),
        ({"is_closed": "", "is_closed_won": None}, "open"),
    ],
)
def test_req006_the_closed_flags_give_the_status_of_a_deal_in_every_pipeline(
    payload: dict[str, Any], status: str
) -> None:
    assert deal_status(payload) == status


@pytest.mark.req("REQ-006")
@pytest.mark.parametrize(
    ("value", "amount"),
    [
        ("12000.50", Decimal("12000.50")),
        (300, Decimal("300")),
        ("", None),
        (None, None),
        ("abc", None),
        ("NaN", None),
        ("1e13", None),
        (True, None),
    ],
)
def test_req006_an_amount_that_is_not_a_number_of_the_column_is_unknown(
    value: Any, amount: Decimal | None
) -> None:
    assert _amount({"amount": value}) == amount


@pytest.mark.req("REQ-006")
@pytest.mark.parametrize(
    ("value", "day"),
    [
        ("2026-12-15T00:00:00.000Z", date(2026, 12, 15)),
        ("2026-12-15T00:30:00+02:00", date(2026, 12, 14)),
        ("2026-12-15", date(2026, 12, 15)),
        ("not a date", None),
        (1765756800000, None),
    ],
)
def test_req006_a_close_date_is_the_utc_day_and_a_bad_value_is_unknown(
    value: Any, day: date | None
) -> None:
    assert _day({"close_date": value}, "close_date") == day


@pytest.mark.req("REQ-006")
def test_req006_hubspot_has_page_and_run_end_hooks_and_feeds_the_people_matching() -> None:
    assert HOOKS["hubspot"].after_page is map_hubspot
    assert HOOKS["hubspot"].after_run is map_deferred_hubspot
    assert "hubspot" in MATCH_SOURCES


@pytest.mark.integration
@pytest.mark.req("REQ-006")
@pytest.mark.req("REQ-016")
async def test_req006_req016_a_page_with_owner_company_deal_and_link_is_in_core(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    page = [_owner(), _company("11"), _deal("21"), _link("21", "11")]
    counts = await _page(worker_engine, page)
    assert (counts.upserted, counts.skipped) == (3, 0)
    assert await _end(worker_engine) == 1
    assert _rows(migrated_url, DEALS) == [
        (
            "21",
            "Synthetic Deal",
            "default",
            "proposal",
            "open",
            Decimal("12000.50"),
            date(2026, 12, 15),
            "11",
            "Synthetic Owner",
        )
    ]
    identity = _rows(
        migrated_url,
        "SELECT external_id, email FROM core.person_identity"
        " WHERE tenant_id = :t AND source = 'hubspot'",
    )
    assert identity == [("501", EMAIL)]


@pytest.mark.integration
@pytest.mark.req("REQ-016")
async def test_req016_the_same_page_twice_changes_no_row_count(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    page = [_owner(), _company("11"), _deal("21"), _link("21", "11")]
    count = (
        "SELECT (SELECT count(*) FROM core.deal WHERE tenant_id = :t),"
        " (SELECT count(*) FROM core.company WHERE tenant_id = :t),"
        " (SELECT count(*) FROM core.person_identity WHERE tenant_id = :t AND source = 'hubspot'),"
        " (SELECT count(*) FROM core.person WHERE tenant_id = :t AND name = 'Synthetic Owner')"
    )
    await _page(worker_engine, page)
    await _end(worker_engine)
    await _page(worker_engine, page)
    assert await _end(worker_engine) == 0
    assert _rows(migrated_url, count) == [(1, 1, 1, 1)]


@pytest.mark.integration
@pytest.mark.req("REQ-016")
async def test_req016_a_company_of_a_later_page_is_linked_at_run_end(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    await _page(worker_engine, [_deal("21"), _link("21", "11")])
    assert await _end(worker_engine) == 0
    assert _rows(migrated_url, COMPANY_OF) == [("21", None)]
    await _page(worker_engine, [_company("11")])
    assert await _end(worker_engine) == 1
    assert _rows(migrated_url, COMPANY_OF) == [("21", "11")]


@pytest.mark.integration
@pytest.mark.req("REQ-016")
async def test_req016_a_deal_with_two_companies_uses_the_lowest_company_id(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    # "9" is lower than "11" as a number, not as text.
    page = [_company("11"), _company("9"), _deal("21"), _link("21", "11"), _link("21", "9")]
    await _page(worker_engine, page)
    await _end(worker_engine)
    assert _rows(migrated_url, COMPANY_OF) == [("21", "9")]


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_a_link_that_left_raw_leaves_the_deal_at_the_next_run_end(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    await _page(worker_engine, [_company("11"), _deal("21"), _link("21", "11")])
    await _end(worker_engine)
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(
            text("DELETE FROM raw.record WHERE tenant_id = :t AND entity = 'deal_company'"),
            {"t": TENANT},
        )
    engine.dispose()
    assert await _end(worker_engine) == 1
    assert _rows(migrated_url, COMPANY_OF) == [("21", None)]


@pytest.mark.integration
@pytest.mark.req("REQ-006")
async def test_req006_a_company_without_a_name_uses_its_domain_and_one_without_both_is_skipped(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    page = [
        _company("11", name=None, domain="synthetic.example.test"),
        _company("12", name=" ", domain=None),
    ]
    counts = await _page(worker_engine, page)
    assert (counts.upserted, counts.skipped) == (1, 1)
    names = "SELECT source_id, name FROM core.company WHERE tenant_id = :t"
    assert _rows(migrated_url, names) == [("11", "synthetic.example.test")]


@pytest.mark.integration
@pytest.mark.req("REQ-006")
async def test_req006_a_deal_without_a_name_or_an_owner_still_counts(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    await _page(worker_engine, [_deal("21", name=None, owner_id=None, amount=None)])
    rows = _rows(migrated_url, DEALS)
    assert [(r[1], r[5], r[8]) for r in rows] == [(UNNAMED_DEAL, None, None)]


@pytest.mark.integration
@pytest.mark.req("REQ-018")
async def test_req018_an_owner_of_a_moco_person_changes_the_identity_email_and_not_the_person(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    await _page(worker_engine, [_owner()])
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        # What the people matching leaves: one person with a MOCO and a HubSpot identity.
        conn.execute(
            text(
                "UPDATE core.person SET name = 'Synthetic MOCO Person' WHERE tenant_id = :t"
                " AND name = 'Synthetic Owner'"
            ),
            {"t": TENANT},
        )
        conn.execute(
            text(
                "INSERT INTO core.person_identity (tenant_id, person_id, source, external_id,"
                " email) SELECT tenant_id, person_id, 'moco', 'm-1', email"
                " FROM core.person_identity WHERE tenant_id = :t AND source = 'hubspot'"
            ),
            {"t": TENANT},
        )
    engine.dispose()
    counts = await _page(worker_engine, [_owner(name="Renamed", email="new@example.test")])
    assert (counts.upserted, counts.skipped) == (1, 0)
    assert _rows(migrated_url, OWNER_PERSON) == [
        ("Synthetic MOCO Person", EMAIL, "new@example.test")
    ]


@pytest.mark.integration
@pytest.mark.req("REQ-018")
async def test_req018_a_person_that_only_hubspot_knows_follows_the_name_and_email_of_hubspot(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    await _page(worker_engine, [_owner(name=None)])
    assert _rows(migrated_url, OWNER_PERSON) == [("HubSpot owner 501", EMAIL, EMAIL)]
    await _page(worker_engine, [_owner(name="Synthetic Owner", email="new@example.test")])
    assert _rows(migrated_url, OWNER_PERSON) == [
        ("Synthetic Owner", "new@example.test", "new@example.test")
    ]
    # HubSpot sends no name: the person keeps the name that it has.
    await _page(worker_engine, [_owner(name=None, email=None)])
    assert _rows(migrated_url, OWNER_PERSON) == [("Synthetic Owner", None, None)]


@pytest.mark.integration
@pytest.mark.req("REQ-018")
async def test_req018_a_person_of_two_hubspot_owners_keeps_its_name(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    await _page(worker_engine, [_owner()])
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        # What the people matching leaves for two owners with one email: one person.
        conn.execute(
            text(
                "INSERT INTO core.person_identity (tenant_id, person_id, source, external_id,"
                " email) SELECT tenant_id, person_id, 'hubspot', '502', email"
                " FROM core.person_identity WHERE tenant_id = :t AND source = 'hubspot'"
            ),
            {"t": TENANT},
        )
    engine.dispose()
    await _page(worker_engine, [_owner("502", "Second Owner"), _owner("501", "First Owner")])
    names = _rows(migrated_url, "SELECT name FROM core.person WHERE tenant_id = :t")
    assert names == [("Synthetic Owner",)]


@pytest.mark.integration
@pytest.mark.req("REQ-077")
async def test_req077_a_new_owner_without_a_name_never_gets_its_email_as_the_name(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    counts = await _page(worker_engine, [_owner("1", None, None), _owner("2", None, EMAIL)])
    assert (counts.upserted, counts.skipped) == (1, 1)
    found = _rows(
        migrated_url,
        "SELECT i.external_id, p.name, i.email FROM core.person_identity i JOIN core.person p"
        " ON p.id = i.person_id WHERE i.tenant_id = :t AND i.source = 'hubspot'",
    )
    assert found == [("2", "HubSpot owner 2", EMAIL)]


@pytest.mark.integration
@pytest.mark.req("REQ-077")
async def test_req077_a_field_outside_the_allowlist_does_not_reach_core(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    # The page hook gets the unfiltered record; the mapper filters it again.
    deal = _deal("21", name="Synthetic Deal", description="private note")

    async def job(session: AsyncSession) -> Any:
        return await map_hubspot(session, TENANT, [deal])

    await run_job(worker_engine, TENANT, job)
    stored = _rows(migrated_url, "SELECT to_jsonb(d)::text FROM core.deal d WHERE tenant_id = :t")
    assert len(stored) == 1
    assert "private note" not in stored[0][0]


@pytest.mark.integration
@pytest.mark.req("REQ-006")
async def test_req006_an_entity_that_hubspot_does_not_declare_stops_the_page(
    worker_engine: AsyncEngine,
) -> None:
    async def job(session: AsyncSession) -> Any:
        return await map_hubspot(session, TENANT, [RawRecord("contact", "1", {"email": EMAIL})])

    with pytest.raises(ValueError, match="does not map entity"):
        await run_job(worker_engine, TENANT, job)


@pytest.mark.integration
@pytest.mark.req("REQ-019")
async def test_req019_the_pipeline_view_counts_the_mapped_deals_for_management(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    page = [
        _deal("21"),
        _deal("22", stage="closedwon", is_closed="true", is_closed_won="true", amount="100"),
    ]
    await _page(worker_engine, page)
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "SELECT set_config('app.tenant_id', :t, true),"
                " set_config('app.roles', 'management', true)"
            ),
            {"t": TENANT},
        )
        conn.execute(text("SET LOCAL ROLE aiad_app"))
        rows = conn.execute(
            text(
                "SELECT status, sum(deal_count)::int, sum(total_amount) FROM curated.v_pipeline"
                " GROUP BY status ORDER BY status"
            )
        ).all()
    engine.dispose()
    assert [tuple(r) for r in rows] == [
        ("open", 1, Decimal("12000.50")),
        ("won", 1, Decimal("100.00")),
    ]


@pytest.mark.integration
@pytest.mark.req("REQ-006")
@pytest.mark.req("REQ-016")
async def test_req006_a_deal_gets_the_name_and_the_order_of_its_stage_at_run_end(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    await _page(worker_engine, [_stage("default", "proposal", "Proposal sent", 2)])
    await _page(worker_engine, [_deal("21"), _deal("22", stage="unknown"), _deal("23", stage=None)])
    assert _rows(migrated_url, STAGE_OF) == [
        ("21", None, None),
        ("22", None, None),
        ("23", None, None),
    ]
    assert await run_job(worker_engine, TENANT, lambda s: map_deferred_hubspot(s, TENANT)) == 1
    assert _rows(migrated_url, STAGE_OF) == [
        ("21", "Proposal sent", 2),
        ("22", None, None),
        ("23", None, None),
    ]
    assert await _label(worker_engine) == 0


@pytest.mark.integration
@pytest.mark.req("REQ-006")
async def test_req006_with_two_pipelines_the_stage_name_starts_with_the_pipeline_name(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    stages = [
        _stage("default", "proposal", "Proposal", 1),
        _stage("77", "9001", "Proposal", 0, pipeline_label="Partners", pipeline_position=1),
        _stage("77", "9002", "Signed", None, pipeline_label=None, pipeline_position=None),
        # A stage without a name gets no name, also not the name of its pipeline.
        _stage("77", "9003", None, 3, pipeline_label="Partners", pipeline_position=1),
        _stage("77", "9004", None, 4, pipeline_label=None, pipeline_position=1),
    ]
    deals = [
        _deal("21"),
        _deal("22", pipeline="77", stage="9001"),
        _deal("23", pipeline="77", stage="9002"),
        # The same stage ID in another pipeline is another stage.
        _deal("24", pipeline="77", stage="proposal"),
        _deal("25", pipeline="77", stage="9003"),
        _deal("26", pipeline="77", stage="9004"),
    ]
    await _page(worker_engine, [*stages, *deals])
    assert await _label(worker_engine) == 5
    assert _rows(migrated_url, STAGE_OF) == [
        ("21", "Sales: Proposal", 1),
        ("22", "Partners: Proposal", 1000),
        ("23", "Signed", 0),
        ("24", None, None),
        ("25", None, 1003),
        ("26", None, 1004),
    ]


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_a_stage_that_left_raw_clears_the_name_and_a_new_name_replaces_it(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    await _page(worker_engine, [_stage("default", "proposal", "Proposal", 1), _deal("21")])
    await _label(worker_engine)
    await _page(worker_engine, [_stage("default", "proposal", "Offer", 4)])
    assert await _label(worker_engine) == 1
    assert _rows(migrated_url, STAGE_OF) == [("21", "Offer", 4)]
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "DELETE FROM raw.record WHERE tenant_id = :t AND source = 'hubspot'"
                " AND entity = 'pipeline_stage'"
            ),
            {"t": TENANT},
        )
    engine.dispose()
    assert await _label(worker_engine) == 1
    assert _rows(migrated_url, STAGE_OF) == [("21", None, None)]
