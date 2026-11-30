# ruff: noqa: F811
"""People matching and the Admin people mapping with synthetic people (AIAD-139, REQ-018)."""

import asyncio
import uuid
from collections.abc import AsyncIterator, Iterator
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from aiad.auth.csrf import CSRF_COOKIE, CSRF_HEADER, issue_token
from aiad.auth.session import SESSION_COOKIE, SessionInfo, hash_session_id
from aiad.config import Settings
from aiad.connectors.moco.mapping import map_people_time
from aiad.main import create_app
from aiad.model import people_matching
from aiad.model.people_matching import handle_people_match, match_people
from aiad.sync.contract import RawRecord
from aiad.sync.queue import Job
from aiad.tenancy.worker import run_job
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_url

pytestmark = pytest.mark.integration

_SECRET = "test-only-session-secret"  # noqa: S105
_TOKEN = issue_token(_SECRET, hash_session_id("synthetic"))
_COOKIES = {SESSION_COOKIE: "synthetic", CSRF_COOKIE: _TOKEN}
_HEADERS = {"Origin": "http://test", CSRF_HEADER: _TOKEN}
A, B = "code-invention", "ew-tec"
EMAIL = "a.person@example.test"


def _id(n: int) -> str:
    return f"00000000-0000-0000-0000-{n:012d}"


P1, P2, P3, PROJECT = _id(1), _id(2), _id(3), _id(9)


@pytest.fixture
def clean_rows(migrated_url: str) -> Iterator[None]:
    yield
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        for table in ("time_entry", "issue", "person_identity", "person", "project"):
            conn.execute(
                text("DELETE FROM core.{} WHERE tenant_id = ANY(:t)".replace("{}", table)),
                {"t": [A, B]},
            )
        conn.execute(text("DELETE FROM app.user_account WHERE tenant_id = ANY(:t)"), {"t": [A, B]})
        conn.execute(text("DELETE FROM app.job WHERE kind = 'aggregate.refresh'"))
    engine.dispose()


@pytest.fixture
async def worker(migrated_url: str, clean_rows: None) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(
        role_url(migrated_url, "aiad_worker", "AIAD_WORKER_DB_PASSWORD"), pool_size=1
    )
    yield engine
    await engine.dispose()


@pytest.fixture
async def app_engine(migrated_url: str, clean_rows: None) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(
        role_url(migrated_url, "aiad_app", "AIAD_APP_DB_PASSWORD"), pool_size=1
    )
    yield engine
    await engine.dispose()


def _sql(url: str, sql: str, **params: Any) -> list[tuple[Any, ...]]:
    engine = create_engine(url)
    with engine.begin() as conn:
        result = conn.execute(text(sql), params)
        rows = [tuple(r) for r in result] if result.returns_rows else []
    engine.dispose()
    return rows


def _person(url: str, pid: str, name: str, tenant: str = A) -> None:
    _sql(
        url,
        "INSERT INTO core.person (id, tenant_id, name) VALUES (:i, :t, :n)",
        i=pid,
        t=tenant,
        n=name,
    )


def _identity(
    url: str, pid: str, source: str, ext: str, email: str | None, tenant: str = A
) -> None:
    _sql(
        url,
        "INSERT INTO core.person_identity (tenant_id, person_id, source, external_id, email)"
        " VALUES (:t, :p, :s, :e, :m)",
        t=tenant,
        p=pid,
        s=source,
        e=ext,
        m=email,
    )


def _people(url: str, tenant: str = A) -> dict[str, str]:
    rows = _sql(
        url,
        "SELECT source || ':' || external_id, person_id::text FROM core.person_identity"
        " WHERE tenant_id = :t",
        t=tenant,
    )
    return dict(rows)


def _app(engine: AsyncEngine, tenant: str = A, roles: tuple[str, ...] = ("admin",)) -> FastAPI:
    async def lookup(_: bytes) -> SessionInfo:
        return SessionInfo(tenant, "u-1", roles)

    settings = Settings(
        aiad_env="dev",
        session_secret=SecretStr(_SECRET),
        entra_redirect_uri="http://test/api/auth/callback",
    )
    return create_app(settings, engine=engine, session_lookup=lookup)


def _client(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        cookies=_COOKIES,
        headers=_HEADERS,
    )


async def _match(worker: AsyncEngine, tenant: str = A) -> int:
    return await run_job(worker, tenant, match_people)


@pytest.mark.req("REQ-018")
async def test_req018_same_email_in_moco_and_jira_ignoring_case_links_to_one_person(
    worker: AsyncEngine, migrated_url: str
) -> None:
    _person(migrated_url, P1, "Person One")
    _person(migrated_url, P2, "Person One Jira")
    _identity(migrated_url, P1, "moco", "m1", "A.Person@example.test")
    _identity(migrated_url, P2, "jira", "j1", " a.person@EXAMPLE.test ")

    assert await _match(worker) == 1
    assert await _match(worker) == 0  # idempotent

    linked = _people(migrated_url)
    assert linked["moco:m1"] == linked["jira:j1"] == P1
    assert _sql(migrated_url, "SELECT count(*) FROM core.person") == [(1,)]


@pytest.mark.req("REQ-018")
async def test_req018_entra_and_moco_link_without_any_jira_record(
    worker: AsyncEngine, migrated_url: str
) -> None:
    _person(migrated_url, P1, "Person One")
    _identity(migrated_url, P1, "moco", "m1", EMAIL)
    _sql(
        migrated_url,
        "INSERT INTO app.user_account (tenant_id, entra_object_id, display_name, email, roles)"
        " VALUES (:t, 'oid-1', 'Person One', :m, '{}')",
        t=A,
        m=EMAIL.upper(),
    )

    await _match(worker)

    linked = _people(migrated_url)
    assert linked["entra:oid-1"] == linked["moco:m1"]
    assert not any(key.startswith("jira:") for key in linked)


@pytest.mark.req("REQ-018")
async def test_req018_a_merge_moves_the_hours_of_the_removed_person(
    worker: AsyncEngine, migrated_url: str
) -> None:
    _sql(
        migrated_url,
        "INSERT INTO core.project (id, tenant_id, source, source_id, name)"
        " VALUES (:p, :t, 'moco', 'p1', 'Synthetic project')",
        p=PROJECT,
        t=A,
    )
    _person(migrated_url, P1, "Person One")
    _person(migrated_url, P2, "Person One Jira")
    _identity(migrated_url, P1, "moco", "m1", EMAIL)
    _identity(migrated_url, P2, "jira", "j1", EMAIL)
    _sql(
        migrated_url,
        "INSERT INTO core.time_entry (tenant_id, source, source_id, person_id, project_id,"
        " entry_date, hours, billable) VALUES (:t, 'jira', 'w1', :p, :j, '2026-01-05', 2, true)",
        t=A,
        p=P2,
        j=PROJECT,
    )

    await _match(worker)

    assert _sql(migrated_url, "SELECT person_id::text FROM core.time_entry") == [(P1,)]


@pytest.mark.req("REQ-018")
async def test_req018_a_manual_override_stays_after_the_next_sync(
    worker: AsyncEngine, app_engine: AsyncEngine, migrated_url: str
) -> None:
    _person(migrated_url, P1, "Person One")
    _person(migrated_url, P2, "Person Two")
    _identity(migrated_url, P1, "moco", "m1", EMAIL)
    _identity(migrated_url, P2, "jira", "j1", EMAIL)  # same email: matching would merge
    url = f"/api/admin/people/{P2}/identities"

    async with _client(_app(app_engine)) as client:
        response = await client.put(
            url, json={"identities": [{"source": "jira", "externalId": "j1"}]}
        )
    assert response.status_code == 200

    user = RawRecord(
        "user",
        "m1",
        {"id": "m1", "firstname": "A", "lastname": "Person", "email": EMAIL, "active": True},
    )
    await run_job(worker, A, lambda s: map_people_time(s, A, [user]))  # the MOCO sync step
    await _match(worker)
    await _match(worker)

    linked = _people(migrated_url)
    assert linked["jira:j1"] == P2
    assert linked["moco:m1"] == P1
    assert _sql(
        migrated_url, "SELECT manual_override FROM core.person_identity WHERE source = 'jira'"
    ) == [(True,)]


@pytest.mark.req("REQ-018")
async def test_req018_unmatched_list_holds_people_with_fewer_than_two_sources(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _person(migrated_url, P1, "Person Linked")
    _person(migrated_url, P2, "Person Alone")
    _identity(migrated_url, P1, "moco", "m1", EMAIL)
    _identity(migrated_url, P1, "entra", "o1", EMAIL)
    _identity(migrated_url, P2, "moco", "m2", "b.person@example.test")
    _person(migrated_url, P3, "Person Other Tenant", B)
    _identity(migrated_url, P3, "moco", "m3", None, B)

    async with _client(_app(app_engine)) as client:
        listed = (await client.get("/api/admin/people/unmatched")).json()

    assert listed == [
        {"id": P2, "name": "Person Alone", "email": None, "sources": ["moco"]},
    ]


@pytest.mark.req("REQ-018")
async def test_req018_override_to_an_unknown_identity_or_person_changes_nothing(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _person(migrated_url, P1, "Person One")
    _identity(migrated_url, P1, "moco", "m1", EMAIL)
    good = {"source": "moco", "externalId": "m1"}
    bad = {"source": "jira", "externalId": "missing"}

    async with _client(_app(app_engine)) as client:
        unknown_identity = await client.put(
            f"/api/admin/people/{P1}/identities", json={"identities": [good, bad]}
        )
        unknown_person = await client.put(
            f"/api/admin/people/{P2}/identities", json={"identities": [good]}
        )
        invalid = await client.put(
            f"/api/admin/people/{P1}/identities", json={"identities": [good], "extra": 1}
        )

    assert (unknown_identity.status_code, unknown_person.status_code, invalid.status_code) == (
        422,
        404,
        422,
    )
    assert _sql(migrated_url, "SELECT manual_override FROM core.person_identity") == [(False,)]


@pytest.mark.req("REQ-018")
async def test_req018_an_override_cannot_reach_identities_of_another_tenant(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _person(migrated_url, P1, "Person One")
    _person(migrated_url, P3, "Person Other Tenant", B)
    _identity(migrated_url, P3, "moco", "m3", EMAIL, B)

    async with _client(_app(app_engine, A)) as client:
        response = await client.put(
            f"/api/admin/people/{P1}/identities",
            json={"identities": [{"source": "moco", "externalId": "m3"}]},
        )

    assert response.status_code == 422
    assert _people(migrated_url, B)["moco:m3"] == P3


@pytest.mark.req("REQ-018")
async def test_req018_an_empty_list_releases_the_override_of_the_person(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _person(migrated_url, P1, "Person One")
    _identity(migrated_url, P1, "moco", "m1", EMAIL)
    _sql(migrated_url, "UPDATE core.person_identity SET manual_override = true")

    async with _client(_app(app_engine)) as client:
        response = await client.put(f"/api/admin/people/{P1}/identities", json={"identities": []})

    assert response.status_code == 200
    assert _sql(migrated_url, "SELECT manual_override FROM core.person_identity") == [(False,)]


@pytest.mark.req("REQ-018")
async def test_req018_only_an_admin_reaches_the_people_routes(app_engine: AsyncEngine) -> None:
    async with _client(_app(app_engine, roles=("management",))) as client:
        assert (await client.get("/api/admin/people/unmatched")).status_code == 403
        put = await client.put(f"/api/admin/people/{P1}/identities", json={"identities": []})
        assert put.status_code == 403


@pytest.mark.req("REQ-018")
async def test_req018_the_database_refuses_the_functions_to_other_roles(
    worker: AsyncEngine, migrated_url: str
) -> None:
    async def unmatched(session: Any) -> None:
        await session.execute(text("SELECT * FROM core.admin_unmatched_people()"))

    with pytest.raises(Exception, match="permission denied"):
        await run_job(worker, A, unmatched)


@pytest.mark.req("REQ-018")
async def test_req018_the_job_queues_one_aggregate_refresh_after_a_merge(
    worker: AsyncEngine, migrated_url: str
) -> None:
    _person(migrated_url, P1, "Person One")
    _person(migrated_url, P2, "Person One Jira")
    _identity(migrated_url, P1, "moco", "m1", EMAIL)
    _identity(migrated_url, P2, "jira", "j1", EMAIL)
    job = Job(uuid.uuid4(), A, "low", "people.match", {}, 1, 3, "w")

    await run_job(worker, A, lambda s: handle_people_match(s, job))
    await run_job(worker, A, lambda s: handle_people_match(s, job))

    assert _sql(migrated_url, "SELECT tenant_id FROM app.job WHERE kind = 'aggregate.refresh'") == [
        (A,)
    ]


@pytest.mark.req("REQ-018")
async def test_req018_a_run_with_a_stale_group_does_not_move_a_new_override(
    worker: AsyncEngine, migrated_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _person(migrated_url, P1, "Person One")
    _person(migrated_url, P2, "Person Two")
    _identity(migrated_url, P1, "moco", "m1", EMAIL)
    _identity(migrated_url, P2, "jira", "j1", EMAIL)
    _sql(
        migrated_url, "UPDATE core.person_identity SET manual_override = true WHERE source = 'jira'"
    )
    # The group the run read before the Admin saved the override.
    stale = text(
        "SELECT array_agg(id) AS ids, array_agg(person_id) AS people, array_agg(source) AS sources"
        " FROM core.person_identity"
    )
    monkeypatch.setattr(people_matching, "_GROUPS", stale)

    await _match(worker)

    assert _people(migrated_url)["jira:j1"] == P2


@pytest.mark.req("REQ-018")
async def test_req018_an_override_waits_for_a_running_match_job(
    worker: AsyncEngine, app_engine: AsyncEngine, migrated_url: str
) -> None:
    _person(migrated_url, P1, "Person One")
    _identity(migrated_url, P1, "moco", "m1", EMAIL)
    held, release = asyncio.Event(), asyncio.Event()

    async def hold(session: Any) -> None:
        await session.execute(people_matching._LOCK)
        held.set()
        await release.wait()

    holder = asyncio.create_task(run_job(worker, A, hold))
    await held.wait()
    async with _client(_app(app_engine)) as client:
        put = asyncio.create_task(
            client.put(f"/api/admin/people/{P1}/identities", json={"identities": []})
        )
        await asyncio.sleep(0.5)
        blocked = not put.done()
        release.set()
        await holder
        response = await put
    assert blocked
    assert response.status_code == 200


@pytest.mark.req("REQ-018")
async def test_req018_an_identity_takes_only_the_records_of_its_source(
    worker: AsyncEngine, migrated_url: str
) -> None:
    _sql(
        migrated_url,
        "INSERT INTO core.project (id, tenant_id, source, source_id, name)"
        " VALUES (:p, :t, 'moco', 'p1', 'Synthetic project')",
        p=PROJECT,
        t=A,
    )
    _person(migrated_url, P1, "Person One")
    _person(migrated_url, P2, "Person Two")
    _identity(migrated_url, P1, "moco", "m1", EMAIL)
    _identity(migrated_url, P2, "jira", "j1", EMAIL)
    _identity(migrated_url, P2, "entra", "o2", "person.two@example.test")
    for source, sid in (("jira", "w1"), ("moco", "w2")):
        _sql(
            migrated_url,
            "INSERT INTO core.time_entry (tenant_id, source, source_id, person_id, project_id,"
            " entry_date, hours, billable) VALUES (:t, :s, :i, :p, :j, '2026-01-05', 2, true)",
            t=A,
            s=source,
            i=sid,
            p=P2,
            j=PROJECT,
        )
    _sql(
        migrated_url,
        "INSERT INTO core.issue (tenant_id, source, source_id, assignee_id, issue_key, status,"
        " created_at) VALUES (:t, 'jira', 'i1', :p, 'SYN-1', 'open', now())",
        t=A,
        p=P2,
    )

    await _match(worker)

    moved = dict(_sql(migrated_url, "SELECT source, person_id::text FROM core.time_entry"))
    assert moved == {"jira": P1, "moco": P2}
    assert _sql(migrated_url, "SELECT assignee_id::text FROM core.issue") == [(P1,)]
    assert _people(migrated_url)["entra:o2"] == P2  # the person with the Entra identity stays


@pytest.mark.req("REQ-018")
async def test_req018_the_functions_refuse_a_session_without_roles(
    app_engine: AsyncEngine,
) -> None:
    async with app_engine.begin() as conn:
        await conn.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": A})
        with pytest.raises(Exception, match="role admin required"):
            await conn.execute(text("SELECT * FROM core.admin_unmatched_people()"))


def _entry(url: str, sid: str, source: str, person: str) -> None:
    _sql(
        url,
        "INSERT INTO core.time_entry (tenant_id, source, source_id, person_id, project_id,"
        " entry_date, hours, billable) VALUES (:t, :s, :i, :p, :j, '2026-01-05', 2, true)",
        t=A,
        s=source,
        i=sid,
        p=person,
        j=PROJECT,
    )


def _project(url: str) -> None:
    _sql(
        url,
        "INSERT INTO core.project (id, tenant_id, source, source_id, name)"
        " VALUES (:p, :t, 'moco', 'p1', 'Synthetic project')",
        p=PROJECT,
        t=A,
    )


async def _put(app_engine: AsyncEngine, person: str, identities: list[tuple[str, str]]) -> int:
    body = {"identities": [{"source": s, "externalId": e} for s, e in identities]}
    async with _client(_app(app_engine)) as client:
        return (await client.put(f"/api/admin/people/{person}/identities", json=body)).status_code


@pytest.mark.req("REQ-018")
async def test_req018_a_manual_move_takes_the_records_of_its_source_only(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _project(migrated_url)
    _person(migrated_url, P1, "Person One")
    _person(migrated_url, P2, "Person Two")
    _identity(migrated_url, P1, "entra", "o1", "one@example.test")
    _identity(migrated_url, P1, "moco", "m1", "one@example.test")
    _identity(migrated_url, P2, "jira", "j1", "two@example.test")
    _entry(migrated_url, "w1", "moco", P1)
    _entry(migrated_url, "w2", "jira", P1)

    assert await _put(app_engine, P2, [("moco", "m1"), ("jira", "j1")]) == 200

    assert _people(migrated_url)["moco:m1"] == P2
    assert _sql(
        migrated_url, "SELECT manual_override FROM core.person_identity WHERE source = 'moco'"
    ) == [(True,)]
    entries = dict(_sql(migrated_url, "SELECT source, person_id::text FROM core.time_entry"))
    assert entries == {"moco": P2, "jira": P1}
    assert _sql(migrated_url, "SELECT 1 FROM core.person WHERE id = :p", p=P1) == [(1,)]


@pytest.mark.req("REQ-018")
async def test_req018_a_manual_move_of_the_last_identity_merges_the_old_person(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _project(migrated_url)
    _person(migrated_url, P1, "Person One")
    _person(migrated_url, P2, "Person Two")
    _identity(migrated_url, P1, "moco", "m1", "one@example.test")
    _identity(migrated_url, P2, "jira", "j1", "two@example.test")
    _entry(migrated_url, "w1", "moco", P1)
    _entry(migrated_url, "w2", "jira", P1)

    assert await _put(app_engine, P2, [("moco", "m1")]) == 200

    assert _sql(migrated_url, "SELECT 1 FROM core.person WHERE id = :p", p=P1) == []
    entries = dict(_sql(migrated_url, "SELECT source, person_id::text FROM core.time_entry"))
    assert entries == {"moco": P2, "jira": P2}


@pytest.mark.req("REQ-018")
async def test_req018_records_stay_when_the_old_person_keeps_another_identity_of_the_source(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _project(migrated_url)
    _person(migrated_url, P1, "Person One")
    _person(migrated_url, P2, "Person Two")
    _identity(migrated_url, P1, "moco", "m1", "one@example.test")
    _identity(migrated_url, P1, "moco", "m2", "one.b@example.test")
    _entry(migrated_url, "w1", "moco", P1)

    assert await _put(app_engine, P2, [("moco", "m2")]) == 200

    assert _people(migrated_url)["moco:m2"] == P2
    assert _sql(migrated_url, "SELECT person_id::text FROM core.time_entry") == [(P1,)]
