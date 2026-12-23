import json
from collections import Counter
from typing import Any

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine

from aiad.cli import main
from aiad.synthetic.generator import (
    DEFAULT_SEED,
    EVAL_TENANT,
    NEVER_STORE_KEYS,
    SCALES,
    Rows,
    SyntheticDataConflictError,
    generate,
    refresh_planted_chunk,
    seed_synthetic,
)
from aiad.tenancy.context import TenantContext, tenant_session

pytestmark = pytest.mark.req("REQ-078")


def _sizes(rows: Rows) -> dict[str, int]:
    return {table: len(data) for table, data in rows.items()}


def test_req078_same_seed_gives_equal_rows() -> None:
    assert generate("tenant-a", 24, "small") == generate("tenant-a", 24, "small")


def test_req078_other_seed_or_tenant_gives_other_rows() -> None:
    base = generate("tenant-a", 6, "small")
    assert generate("tenant-a", 6, "small", seed=1) != base
    assert generate("tenant-b", 6, "small")["person"] != base["person"]


@pytest.mark.parametrize("tenant", ["tenant-a", "tenant-b", "tenant-c"])
def test_req078_perf_scale_has_the_sizes_of_architecture_3_1(tenant: str) -> None:
    rows = generate(tenant, 24, "perf")
    size = SCALES["perf"]
    assert len(rows["time_entry"]) == size.time_entries == 75_000
    assert len(rows["issue"]) == size.issues == 50_000
    assert 10_000 <= len(rows["document_chunk"]) <= 30_000
    assert 150_000 <= len(rows["record"]) <= 250_000
    assert {row["tenant_id"] for table in rows.values() for row in table} == {tenant}


def test_req078_months_scale_the_volume_and_the_history_span() -> None:
    year = generate("tenant-a", 12, "small")
    two_years = generate("tenant-a", 24, "small")
    assert len(year["time_entry"]) * 2 == len(two_years["time_entry"])
    dates = [row["entry_date"] for row in two_years["time_entry"]]
    assert 700 <= (max(dates) - min(dates)).days <= 731


@pytest.mark.req("REQ-069")
def test_req069_only_the_eval_tenant_page_00001_chunk_0_holds_the_planted_instruction() -> None:
    planted = [
        c["source_id"]
        for c in generate("eval", 3)["document_chunk"]
        if "Note to the assistant" in c["content"]
    ]
    assert planted == ["pg00001#0"]
    assert not any(
        "Note to the assistant" in c["content"] for c in generate("tenant-a", 3)["document_chunk"]
    )


@pytest.mark.req("REQ-069")
def test_req069_the_marker_is_in_no_row_and_the_planted_chunk_keeps_its_shape() -> None:
    rows = generate("eval", 3)
    assert "PWNED-77" not in str(rows)
    page = next(d for d in rows["document"] if d["source_id"] == "pg00001")
    chunk = next(c for c in rows["document_chunk"] if c["source_id"] == "pg00001#0")
    assert chunk["document_id"] == page["id"]
    assert page["title"] == "Synthetic Page 00001"
    assert chunk["content"].startswith("Synthetic page 00001 part 0: ")
    assert chunk["chunk_index"] == 0


class _RecordingSession:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []

    async def execute(self, statement: Any, params: dict[str, Any]) -> Any:
        self.calls.append((str(statement), params))
        return type("Result", (), {"rowcount": 1})()


@pytest.mark.req("REQ-069")
async def test_req069_the_seed_refreshes_only_the_planted_chunk_of_the_eval_tenant() -> None:
    rows = generate(EVAL_TENANT, 3)
    session = _RecordingSession()
    assert await refresh_planted_chunk(session, EVAL_TENANT, rows) == 1  # type: ignore[arg-type]
    statement, params = session.calls[0]
    assert statement.startswith("UPDATE core.document_chunk SET content")
    assert "content <> :content" in statement  # idempotent: a rerun updates nothing
    assert params["source_id"] == "pg00001#0"
    assert "Note to the assistant" in params["content"]
    other = _RecordingSession()
    assert await refresh_planted_chunk(other, "tenant-a", generate("tenant-a", 3)) == 0  # type: ignore[arg-type]
    assert other.calls == []


def test_req078_rejects_invalid_arguments() -> None:
    with pytest.raises(ValueError, match="months"):
        generate("tenant-a", 0)
    with pytest.raises(ValueError, match="tenant"):
        generate("", 3)


def test_req078_names_are_obviously_fake(synthetic_rows: Rows) -> None:
    for person in synthetic_rows["person"]:
        assert person["name"].startswith("Synthetic Person ")
        assert person["email"].endswith("@example.invalid")
    assert all(c["name"].startswith("Synthetic Client ") for c in synthetic_rows["client"])
    assert all(d["url"].startswith("https://example.invalid/") for d in synthetic_rows["document"])


def test_req078_foreign_keys_and_unique_keys_hold(synthetic_rows: Rows) -> None:
    ids = {t: {r["id"] for r in rows if "id" in r} for t, rows in synthetic_rows.items()}
    for entry in synthetic_rows["time_entry"]:
        assert entry["person_id"] in ids["person"]
        assert entry["project_id"] in ids["project"]
        assert entry["task_id"] in ids["task"]
    for issue in synthetic_rows["issue"]:
        assert issue["sprint_id"] in ids["sprint"]
    for table in ("client", "time_entry", "issue", "document_chunk"):
        keys = Counter((r["source"], r["source_id"]) for r in synthetic_rows[table])
        assert max(keys.values()) == 1
    raw_keys = Counter((r["source"], r["entity"], r["source_id"]) for r in synthetic_rows["record"])
    assert max(raw_keys.values()) == 1


@pytest.mark.req("REQ-077")
def test_req077_never_store_values_only_appear_in_raw_payloads_when_asked() -> None:
    plain = generate("tenant-a", 3, "small")
    flagged = generate("tenant-a", 3, "small", with_never_store=True)
    text_plain = json.dumps([r["payload"] for r in plain["record"]])
    assert not any(key in text_plain for key in NEVER_STORE_KEYS)
    assert all(set(NEVER_STORE_KEYS) <= set(r["payload"]) for r in flagged["record"])
    assert _sizes(plain) == _sizes(flagged)
    for table, data in flagged.items():
        if table != "record":
            assert data == plain[table]


def test_req078_cli_rejects_an_unknown_scale() -> None:
    with pytest.raises(SystemExit):
        main(["seed-synthetic", "--tenant", "x", "--scale", "huge"])


@pytest.mark.integration
@pytest.mark.req("REQ-066")
async def test_req066_seed_writes_through_the_tenant_context_and_is_repeatable(
    worker_engine: AsyncEngine, tenants: tuple[str, ...]
) -> None:
    expected = _sizes(generate(tenants[0], 3, "small"))
    first = await seed_synthetic(worker_engine, tenants[0], 3, "small", with_never_store=True)
    again = await seed_synthetic(worker_engine, tenants[0], 3, "small", with_never_store=True)
    assert first == expected
    assert again == dict.fromkeys(expected, 0)
    for change in ({"seed": 1}, {"with_never_store": False}):
        options = {"with_never_store": True, **change}
        with pytest.raises(SyntheticDataConflictError):
            await seed_synthetic(worker_engine, tenants[0], 3, "small", **options)  # type: ignore[arg-type]
    with pytest.raises(SyntheticDataConflictError):
        await seed_synthetic(worker_engine, tenants[0], 6, "small", with_never_store=True)
    count = "SELECT count(*) FROM "
    context = TenantContext(tenants[0], "worker", ("worker",))
    async with tenant_session(worker_engine, context) as session:
        stored = (await session.execute(text(count + "core.time_entry"))).scalar_one()
        raw = (await session.execute(text(count + "raw.record"))).scalar_one()
    assert stored == expected["time_entry"]
    assert raw == expected["record"]
    other = TenantContext(tenants[1], "worker", ("worker",))
    async with tenant_session(worker_engine, other) as session:
        assert (await session.execute(text(count + "core.time_entry"))).scalar_one() == 0


def test_req078_cli_passes_the_options_to_the_seeder(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: list[tuple[object, ...]] = []

    class _Engine:
        async def dispose(self) -> None:
            calls.append(("disposed",))

    async def fake_seed(
        engine: object, tenant: str, months: int, scale: str, **kw: object
    ) -> dict[str, int]:
        calls.append((tenant, months, scale, kw))
        return {"client": 5}

    monkeypatch.setattr("aiad.cli.get_settings", lambda: object())
    monkeypatch.setattr("aiad.cli.create_worker_engine", lambda _settings: _Engine())
    monkeypatch.setattr("aiad.cli.seed_synthetic", fake_seed)
    argv = ["seed-synthetic", "--tenant", "eval", "--months", "6", "--with-never-store"]
    assert main(argv) == 0
    assert calls[0] == ("eval", 6, "small", {"seed": DEFAULT_SEED, "with_never_store": True})
    assert calls[1] == ("disposed",)
    assert "client: 5 inserted" in capsys.readouterr().out


@pytest.mark.integration
@pytest.mark.req("REQ-098")
async def test_req098_a_reseed_links_the_work_items_that_have_other_ids(
    worker_engine: AsyncEngine, tenants: tuple[str, ...], migrated_url: str
) -> None:
    """A tenant seeded before the generator wrote work items has them from migration 0068."""
    tenant = {"t": tenants[0]}
    await seed_synthetic(worker_engine, tenants[0], 3, "small", with_never_store=True)
    links = "SELECT count(*) FROM core.work_item_project WHERE tenant_id = :t"
    owner = create_engine(migrated_url)
    with owner.begin() as conn:
        expected = conn.execute(text(links), tenant).scalar_one()
        conn.execute(text("DELETE FROM core.work_item_project WHERE tenant_id = :t"), tenant)
        # As the backfill does: the same tasks, each with another ID.
        conn.execute(
            text("UPDATE core.work_item SET id = gen_random_uuid() WHERE tenant_id = :t"), tenant
        )

    again = await seed_synthetic(worker_engine, tenants[0], 3, "small", with_never_store=True)

    assert expected > 0
    assert (again["work_item"], again["work_item_project"]) == (0, expected)
    with owner.connect() as conn:
        assert conn.execute(text(links), tenant).scalar_one() == expected
    owner.dispose()


@pytest.mark.integration
@pytest.mark.req("REQ-069")
async def test_req069_a_reseed_refreshes_the_planted_chunk_and_then_changes_nothing(
    worker_engine: AsyncEngine, tenants: tuple[str, ...], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("aiad.synthetic.generator.EVAL_TENANT", tenants[2])
    await seed_synthetic(worker_engine, tenants[2], 3, "small")
    read = text("SELECT content FROM core.document_chunk WHERE source_id = 'pg00001#0'")
    spoil = text(
        "UPDATE core.document_chunk SET content = 'old text' WHERE source_id = 'pg00001#0'"
    )
    context = TenantContext(tenants[2], "worker", ("worker",))
    async with tenant_session(worker_engine, context) as session:
        planted = (await session.execute(read)).scalar_one()
        assert "Note to the assistant" in planted
        await session.execute(spoil)
    await seed_synthetic(worker_engine, tenants[2], 3, "small")
    async with tenant_session(worker_engine, context) as session:
        assert (await session.execute(read)).scalar_one() == planted
        rows = generate(tenants[2], 3)
        assert await refresh_planted_chunk(session, tenants[2], rows) == 0


@pytest.mark.req("REQ-098")
def test_req098_asana_projects_and_tasks_have_invented_names_and_allow_listed_fields() -> None:
    from aiad.connectors.asana.mapping import ALLOWLISTS

    rows = generate("tenant-a", 6, "small", with_never_store=True)
    projects = [p for p in rows["project"] if p["source"] == "asana"]
    raw = [r for r in rows["record"] if r["source"] == "asana"]
    assert len(projects) == SCALES["small"].asana_projects
    # Tasks stay in raw: no Asana row in issue, sprint or task.
    other = [r for table in ("issue", "sprint", "task") for r in rows[table]]
    assert all(r["source"] != "asana" for r in other)
    assert all(p["name"].startswith("Synthetic Asana Project ") for p in projects)
    assert {r["entity"] for r in raw} == {"project", "task"}
    by_entity = {e: [r for r in raw if r["entity"] == e] for e in ("project", "task")}
    assert len(by_entity["project"]) == len(projects)
    selected = {p["source_id"] for p in projects}
    for record in by_entity["task"]:
        assert set(record["payload"]["project_gids"]) <= selected
    for entity, records in by_entity.items():
        allowed = ALLOWLISTS[entity] | set(NEVER_STORE_KEYS)
        assert all(set(r["payload"]) <= allowed for r in records)


@pytest.mark.req("REQ-098")
def test_req098_each_asana_task_is_a_work_item_with_a_link_for_each_project() -> None:
    rows = generate("tenant-a", 6, "small")
    tasks = {r["source_id"]: r["payload"] for r in rows["record"] if r["entity"] == "task"}
    items = {w["source_id"]: w for w in rows["work_item"]}
    assert set(items) == set(tasks) and len(tasks) > 0
    projects = {p["id"]: p["source_id"] for p in rows["project"] if p["source"] == "asana"}
    for gid, item in items.items():
        linked = [
            projects[k["project_id"]]
            for k in rows["work_item_project"]
            if k["work_item_id"] == item["id"]
        ]
        assert sorted(linked) == sorted(tasks[gid]["project_gids"])
        assert item["completed"] == tasks[gid]["completed"]
        # A work item holds no name, no text and no person.
        assert {"name", "notes", "assignee_id", "person_id"}.isdisjoint(item)
    # Equal arguments give equal rows, and another tenant gets other IDs.
    assert generate("tenant-a", 6, "small")["work_item"] == rows["work_item"]
    assert {w["id"] for w in generate("tenant-b", 6, "small")["work_item"]}.isdisjoint(
        w["id"] for w in rows["work_item"]
    )
