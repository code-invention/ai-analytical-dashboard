from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from aiad import cli
from aiad.admin.excluded_pages import add_pages, normalize_page_id, parse_import
from aiad.auth.csrf import CSRF_COOKIE, CSRF_HEADER, issue_token
from aiad.auth.session import SESSION_COOKIE, SessionInfo, hash_session_id
from aiad.config import Settings
from aiad.main import create_app
from aiad.tenancy.context import TenantContext, tenant_session
from aiad.tenancy.worker import run_job
from isolation.support import role_url

_SECRET = "test-only-session-secret"  # noqa: S105
_TOKEN = issue_token(_SECRET, hash_session_id("synthetic"))
_COOKIES = {SESSION_COOKIE: "synthetic", CSRF_COOKIE: _TOKEN}
_HEADERS = {"Origin": "http://test", CSRF_HEADER: _TOKEN}
A, B = "code-invention", "ew-tec"
URL = "/api/admin/teamos/excluded-pages"
PAGE_1 = "11111111-2222-3333-4444-555555555555"
PAGE_1_NORMAL = "11111111222233334444555555555555"
PAGE_2 = "aaaaaaaabbbbccccddddeeeeeeeeeeee"
_JOBS = "SELECT tenant_id, lane, payload->>'source' FROM app.job WHERE kind = 'sync.reconcile'"


def _app(
    engine: AsyncEngine | None = None, tenant: str = A, roles: tuple[str, ...] = ("admin",)
) -> FastAPI:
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


def _rows(url: str, sql: str) -> list[tuple[Any, ...]]:
    engine = create_engine(url)
    with engine.connect() as conn:
        rows = [tuple(r) for r in conn.execute(text(sql))]
    engine.dispose()
    return rows


@pytest.fixture
async def worker_engine(migrated_url: str, clean_rows: None) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(
        role_url(migrated_url, "aiad_worker", "AIAD_WORKER_DB_PASSWORD"), pool_size=1
    )
    yield engine
    await engine.dispose()


# --- no database ---


@pytest.mark.req("REQ-057")
def test_req057_page_ids_are_normalised_and_checked() -> None:
    assert normalize_page_id(f" {PAGE_1.upper()} ") == PAGE_1_NORMAL
    for bad in ("", "not-a-page", PAGE_1_NORMAL[:-1], PAGE_1_NORMAL + "0", "g" * 32):
        with pytest.raises(ValueError, match="page ID"):
            normalize_page_id(bad)


@pytest.mark.req("REQ-057")
def test_req057_import_file_skips_comments_and_names_the_bad_line() -> None:
    dashed = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
    lines = ["# HR pages (synthetic)", "", PAGE_1, f"  {dashed}  ", PAGE_2]
    assert parse_import(lines) == [PAGE_1_NORMAL, PAGE_2, PAGE_2]
    with pytest.raises(ValueError, match="line 2"):
        parse_import([PAGE_2, "oops"])


@pytest.mark.req("REQ-077")
def test_req077_import_rejects_text_after_the_page_id_without_echoing_it() -> None:
    with pytest.raises(ValueError, match="line 2: only one page ID per line") as error:
        parse_import([PAGE_2, f"{PAGE_1} Synthetic salary review"])
    assert "salary" not in str(error.value)


@pytest.mark.req("REQ-057")
def test_req057_import_command_refuses_an_empty_tenant(tmp_path: Path) -> None:
    file = tmp_path / "hr.txt"
    file.write_text(PAGE_2, encoding="utf-8")
    with pytest.raises(SystemExit) as exit_info:
        cli.main(["excluded-pages", "import", " ", str(file)])
    assert exit_info.value.code == 2


@pytest.mark.req("REQ-057")
async def test_req057_only_admin_reaches_the_excluded_pages_routes() -> None:
    async with _client(_app(roles=("management",))) as client:
        assert (await client.get(URL)).status_code == 403
        assert (await client.post(URL, json={"pageId": PAGE_2})).status_code == 403
        assert (await client.delete(f"{URL}/{PAGE_2}")).status_code == 403


# --- API with a database ---


@pytest.mark.integration
@pytest.mark.req("REQ-057")
async def test_req057_added_page_is_listed_and_queues_one_reconcile_job(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine)) as client:
        first = await client.post(URL, json={"pageId": PAGE_1})
        second = await client.post(URL, json={"pageId": PAGE_2})
        listed = (await client.get(URL)).json()
    assert (first.status_code, second.status_code) == (201, 201)
    assert [p["pageId"] for p in listed] == [PAGE_1_NORMAL, PAGE_2]
    assert all(set(p) == {"pageId", "addedAt"} for p in listed)  # REQ-077: no title
    # Two adds share the dedupe key of the nightly reconcile: one open job.
    assert _rows(migrated_url, _JOBS) == [(A, "high", "notion")]


@pytest.mark.integration
@pytest.mark.req("REQ-077")
async def test_req077_a_body_with_a_title_is_rejected_and_stores_nothing(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine)) as client:
        response = await client.post(URL, json={"pageId": PAGE_1, "title": "Synthetic HR page"})
    assert response.status_code == 422
    assert "Synthetic HR page" not in response.text  # REQ-077: never echo the body value
    assert _rows(migrated_url, "SELECT 1 FROM app.excluded_page") == []


@pytest.mark.integration
@pytest.mark.req("REQ-057")
async def test_req057_adding_a_listed_page_again_is_a_no_op(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine)) as client:
        assert (await client.post(URL, json={"pageId": PAGE_1})).status_code == 201
        again = await client.post(URL, json={"pageId": PAGE_1_NORMAL.upper()})
    assert again.status_code == 200
    assert len(_rows(migrated_url, "SELECT 1 FROM app.excluded_page")) == 1


@pytest.mark.integration
@pytest.mark.req("REQ-057")
@pytest.mark.parametrize("body", [{"pageId": "not-a-page"}, {"pageId": ""}, {}, {"x": 1}])
async def test_req057_invalid_page_id_is_rejected_and_stores_nothing(
    app_engine: AsyncEngine, migrated_url: str, body: dict[str, Any]
) -> None:
    async with _client(_app(app_engine)) as client:
        response = await client.post(URL, json=body)
    assert response.status_code == 422
    assert _rows(migrated_url, "SELECT 1 FROM app.excluded_page") == []
    assert _rows(migrated_url, _JOBS) == []


@pytest.mark.integration
@pytest.mark.req("REQ-057")
async def test_req057_removed_page_leaves_the_list_and_unknown_page_is_404(
    app_engine: AsyncEngine,
) -> None:
    async with _client(_app(app_engine)) as client:
        await client.post(URL, json={"pageId": PAGE_1})
        assert (await client.delete(f"{URL}/{PAGE_1}")).status_code == 204
        assert (await client.get(URL)).json() == []
        assert (await client.delete(f"{URL}/{PAGE_1}")).status_code == 404
        assert (await client.delete(f"{URL}/nope")).status_code == 422


@pytest.mark.integration
@pytest.mark.req("REQ-057")
async def test_req057_tenant_b_sees_and_removes_none_of_tenant_a_pages(
    app_engine: AsyncEngine,
) -> None:
    async with _client(_app(app_engine, A)) as client:
        await client.post(URL, json={"pageId": PAGE_1})
    async with _client(_app(app_engine, B)) as client:
        assert (await client.get(URL)).json() == []
        assert (await client.delete(f"{URL}/{PAGE_1}")).status_code == 404
    async with _client(_app(app_engine, A)) as client:
        assert len((await client.get(URL)).json()) == 1


@pytest.mark.integration
@pytest.mark.req("REQ-057")
async def test_req057_worker_reads_the_list_of_its_tenant_only(
    app_engine: AsyncEngine, worker_engine: AsyncEngine
) -> None:
    async with _client(_app(app_engine, A)) as client:
        await client.post(URL, json={"pageId": PAGE_1})

    async def read(session: AsyncSession) -> list[str]:
        return [r[0] for r in await session.execute(text("SELECT page_id FROM app.excluded_page"))]

    assert await run_job(worker_engine, A, read) == [PAGE_1_NORMAL]
    assert await run_job(worker_engine, B, read) == []


@pytest.mark.integration
@pytest.mark.req("REQ-057")
async def test_req057_worker_cannot_add_or_remove_pages(
    app_engine: AsyncEngine, worker_engine: AsyncEngine
) -> None:
    async with _client(_app(app_engine, A)) as client:
        await client.post(URL, json={"pageId": PAGE_1})
    pages = [PAGE_2]
    with pytest.raises(DBAPIError):
        await run_job(worker_engine, A, lambda s: add_pages(s, A, pages))

    async def delete(session: AsyncSession) -> None:
        await session.execute(text("DELETE FROM app.excluded_page"))

    with pytest.raises(DBAPIError):
        await run_job(worker_engine, A, delete)


@pytest.mark.integration
@pytest.mark.req("REQ-057")
async def test_req057_management_reads_the_list_but_cannot_add_or_remove(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, A)) as client:
        await client.post(URL, json={"pageId": PAGE_1})
    context = TenantContext(A, "u-2", ("management",))

    async def read(session: AsyncSession) -> list[str]:
        return [r[0] for r in await session.execute(text("SELECT page_id FROM app.excluded_page"))]

    async with tenant_session(app_engine, context) as session:
        assert await read(session) == [PAGE_1_NORMAL]
    with pytest.raises(DBAPIError):
        async with tenant_session(app_engine, context) as session:
            await add_pages(session, A, [PAGE_2])
    async with tenant_session(app_engine, context) as session:
        deleted = await session.execute(text("DELETE FROM app.excluded_page RETURNING 1"))
        assert deleted.all() == []  # RLS hides every row from the delete
    assert len(_rows(migrated_url, "SELECT 1 FROM app.excluded_page")) == 1


@pytest.mark.integration
@pytest.mark.req("REQ-057")
async def test_req057_cli_import_reads_a_file_and_rejects_unknown_tenant_and_bad_lines(
    migrated_url: str,
    owner_url: str,
    clean_rows: None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    url = make_url(owner_url)
    settings = SimpleNamespace(owner_database_url=lambda: url)
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    empty = tmp_path / "empty.txt"
    empty.write_text("# nothing here\n", encoding="utf-8")
    assert cli._read_import(empty) is None
    assert "no page IDs in" in capsys.readouterr().err
    good = tmp_path / "hr.txt"
    good.write_text(f"# synthetic\n{PAGE_1}\n{PAGE_2}\n", encoding="utf-8")
    titled = tmp_path / "titled.txt"
    titled.write_text(f"{PAGE_1} Synthetic salary review\n", encoding="utf-8")
    assert cli._read_import(titled) is None
    err = capsys.readouterr().err
    assert "line 1" in err
    assert "salary" not in err  # REQ-077: never echo the line
    assert cli.main(["excluded-pages", "import", A, str(titled)]) == 1
    capsys.readouterr()
    assert _rows(migrated_url, "SELECT 1 FROM app.excluded_page") == []
    bad = tmp_path / "bad.txt"
    bad.write_text("oops\n", encoding="utf-8")
    assert cli._read_import(bad) is None
    assert "line 1" in capsys.readouterr().err
    pages = cli._read_import(good)
    assert pages is not None
    assert await cli._excluded_pages_import("no-such-tenant", pages) == 1
    assert "unknown tenant" in capsys.readouterr().err
    assert await cli._excluded_pages_import(A, pages) == 0
    assert "2 added" in capsys.readouterr().out
    assert len(_rows(migrated_url, "SELECT 1 FROM app.excluded_page")) == 2
    assert await cli._excluded_pages_import(A, pages) == 0
    assert "0 added, 2 already listed" in capsys.readouterr().out
    assert _rows(migrated_url, _JOBS) == [(A, "high", "notion")]
