"""Upload CSV and XLSX: type by content, size limit, role, tenant folder, cleanup (REQ-046)."""

import io
import zipfile
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
import pytest
from openpyxl import Workbook
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import create_async_engine

from aiad.auth.csrf import CSRF_COOKIE, CSRF_HEADER, issue_token
from aiad.auth.session import SESSION_COOKIE, SessionInfo, hash_session_id
from aiad.config import Settings
from aiad.main import create_app
from aiad.tenancy.worker import run_job
from aiad.uploads.cleanup import purge_expired
from aiad.uploads.sniff import RejectedFileError, sniff_file
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_url

pytestmark = pytest.mark.integration

T, OTHER = "futurebrains", "ew-tec"
USER = "00000000-0000-0000-0000-000000000201"
_SECRET = "test-only-session-secret"  # noqa: S105
_TOKEN = issue_token(_SECRET, hash_session_id("synthetic"))
CSV = b"name,hours\nAlpha,3\nBeta,4\n"


def _xlsx(extra: dict[str, bytes] | None = None) -> bytes:
    book = Workbook()
    book.active.append(["name", "hours"])  # type: ignore[union-attr]
    raw = io.BytesIO()
    book.save(raw)
    if not extra:
        return raw.getvalue()
    with zipfile.ZipFile(raw, "a") as archive:
        for name, data in extra.items():
            archive.writestr(name, data)
    return raw.getvalue()


@asynccontextmanager
async def client_as(
    url: str, folder: Path, roles: tuple[str, ...] = ("management",), tenant: str = T
) -> AsyncIterator[httpx.AsyncClient]:
    engine = create_async_engine(role_url(url, "aiad_app", "AIAD_APP_DB_PASSWORD"))

    async def lookup(_: bytes) -> SessionInfo:
        return SessionInfo(tenant, USER, roles)

    settings = Settings(
        aiad_env="dev",
        session_secret=SecretStr(_SECRET),
        entra_redirect_uri="http://test/api/auth/callback",
        upload_dir=str(folder),
    )
    app = create_app(settings, engine=engine, session_lookup=lookup)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        cookies={SESSION_COOKIE: "synthetic", CSRF_COOKIE: _TOKEN},
        headers={"Origin": "http://test", CSRF_HEADER: _TOKEN},
    ) as http:
        yield http
    await engine.dispose()


@pytest.fixture
def db(migrated_url: str) -> Any:  # noqa: F811
    owner = create_engine(migrated_url)
    with owner.begin() as conn:
        conn.execute(text("DELETE FROM app.upload"))
    yield migrated_url
    with owner.begin() as conn:
        conn.execute(text("DELETE FROM app.upload"))
    owner.dispose()


def _post(http: httpx.AsyncClient, name: str, data: bytes) -> Any:
    return http.post("/api/uploads", files={"file": (name, data, "application/octet-stream")})


def _stored(folder: Path) -> list[Path]:
    return [p for p in folder.rglob("*") if p.is_file()]


@pytest.mark.req("REQ-046")
async def test_req046_csv_and_xlsx_are_stored_in_the_tenant_folder_with_a_server_name(
    db: str, tmp_path: Path
) -> None:
    async with client_as(db, tmp_path) as http:
        csv = await _post(http, "hours.csv", CSV)
        xlsx = await _post(http, "hours.xlsx", _xlsx())
    assert csv.status_code == xlsx.status_code == 201
    assert csv.json()["status"] == "received"
    assert csv.json()["sizeBytes"] == len(CSV)
    files = _stored(tmp_path)
    assert {p.parent for p in files} == {tmp_path / T}
    assert all(len(p.stem) == 32 and p.stem != "hours" for p in files)
    owner = create_engine(db)
    with owner.connect() as conn:
        rows = conn.execute(text("SELECT tenant_id, kind FROM app.upload ORDER BY kind")).all()
    owner.dispose()
    assert [tuple(r) for r in rows] == [(T, "csv"), (T, "xlsx")]


@pytest.mark.req("REQ-046")
async def test_req046_a_file_over_the_limit_is_refused_while_streaming(
    db: str, tmp_path: Path
) -> None:
    big = b"a,b\n" + b"1,2\n" * (21 * 1024 * 1024 // 4)
    async with client_as(db, tmp_path) as http:
        response = await _post(http, "big.csv", big)
    assert response.status_code == 413
    assert "20 MB" in response.json()["detail"]
    assert _stored(tmp_path) == []


@pytest.mark.req("REQ-046")
async def test_req046_an_exe_renamed_to_csv_is_refused_by_its_content(
    db: str, tmp_path: Path
) -> None:
    async with client_as(db, tmp_path) as http:
        response = await _post(http, "report.csv", b"MZ\x90\x00\x03" + b"\x00" * 200)
    assert response.status_code == 415
    assert _stored(tmp_path) == []


@pytest.mark.req("REQ-046")
async def test_req046_a_name_that_does_not_match_the_content_is_refused(
    db: str, tmp_path: Path
) -> None:
    async with client_as(db, tmp_path) as http:
        wrong = await _post(http, "hours.xlsx", CSV)
        exe_name = await _post(http, "hours.exe", CSV)
    assert wrong.status_code == exe_name.status_code == 415
    assert _stored(tmp_path) == []


@pytest.mark.req("REQ-046")
async def test_req046_an_admin_without_management_gets_403(db: str, tmp_path: Path) -> None:
    async with client_as(db, tmp_path, roles=("admin",)) as http:
        response = await _post(http, "hours.csv", CSV)
    assert response.status_code == 403
    assert _stored(tmp_path) == []


@pytest.mark.req("REQ-046")
async def test_req046_a_post_without_the_csrf_header_is_refused(db: str, tmp_path: Path) -> None:
    async with client_as(db, tmp_path) as http:
        http.headers.pop(CSRF_HEADER)
        response = await _post(http, "hours.csv", CSV)
    assert response.status_code == 403
    assert _stored(tmp_path) == []


@pytest.mark.req("REQ-046")
async def test_req046_a_path_in_the_client_name_never_reaches_the_file_path(
    db: str, tmp_path: Path
) -> None:
    folder = tmp_path / "vol"
    async with client_as(db, folder) as http:
        response = await _post(http, "../../evil/x.csv", CSV)
    assert response.status_code == 201
    assert response.json()["fileName"] == "x.csv"
    assert [p.parent for p in _stored(tmp_path)] == [folder / T]


@pytest.mark.req("REQ-046")
async def test_req046_a_body_without_a_file_part_is_refused(db: str, tmp_path: Path) -> None:
    async with client_as(db, tmp_path) as http:
        response = await http.post("/api/uploads", files={"other": ("a.csv", CSV)})
        not_multipart = await http.post("/api/uploads", json={"a": 1})
    assert response.status_code == 422
    assert not_multipart.status_code == 415


@pytest.mark.req("REQ-046")
async def test_req046_an_old_unconfirmed_upload_is_deleted_by_the_cleanup(
    db: str, tmp_path: Path
) -> None:
    async with client_as(db, tmp_path) as http:
        old = (await _post(http, "old.csv", CSV)).json()["id"]
        fresh = (await _post(http, "new.csv", CSV)).json()["id"]
    owner = create_engine(db)
    with owner.begin() as conn:
        conn.execute(
            text("UPDATE app.upload SET created_at = now() - interval '8 days' WHERE id = :i"),
            {"i": old},
        )
    worker = create_async_engine(role_url(db, "aiad_worker", "AIAD_WORKER_DB_PASSWORD"))

    async def purge(session: Any) -> int:
        return await purge_expired(session, T, str(tmp_path))

    removed = await run_job(worker, T, purge)
    await worker.dispose()
    with owner.connect() as conn:
        state = dict(
            conn.execute(text("SELECT id::text, file_deleted_at IS NOT NULL FROM app.upload")).all()
        )
    owner.dispose()
    assert removed == 1
    assert state == {old: True, fresh: False}
    assert len(_stored(tmp_path)) == 1


@pytest.mark.req("REQ-046")
async def test_req046_management_of_another_tenant_cannot_read_the_row(
    db: str, tmp_path: Path
) -> None:
    async with client_as(db, tmp_path) as http:
        await _post(http, "hours.csv", CSV)
    app_engine = create_async_engine(role_url(db, "aiad_app", "AIAD_APP_DB_PASSWORD"))
    from aiad.tenancy.context import TenantContext, tenant_session

    async with tenant_session(app_engine, TenantContext(OTHER, USER, ("management",))) as s:
        count = (await s.execute(text("SELECT count(*) FROM app.upload"))).scalar_one()
    await app_engine.dispose()
    assert count == 0


@pytest.mark.req("REQ-046")
@pytest.mark.parametrize(
    ("content", "ok"),
    [
        (CSV, True),
        ("\ufeffname;wert\nÄ;1\n".encode(), True),
        (b"a\x00b\n", False),
        (b"\xff\xfeI\x00D\x00", False),
        (b"PK\x03\x04 not really a zip", False),
        (_xlsx({"xl/vbaProject.bin": b"x"}), False),
        (_xlsx({"[Content_Types].xml": b"<macroEnabled/>"}), False),
        (b"   \n", False),
    ],
)
def test_req046_sniff_decides_by_content(tmp_path: Path, content: bytes, ok: bool) -> None:
    path = tmp_path / "f.bin"
    path.write_bytes(content)
    if ok:
        assert sniff_file(path, len(content)) == "csv"
    else:
        with pytest.raises(RejectedFileError):
            sniff_file(path, len(content))


@pytest.mark.req("REQ-046")
def test_req046_sniff_accepts_a_plain_workbook_and_refuses_a_zip_bomb(tmp_path: Path) -> None:
    good = tmp_path / "a.bin"
    good.write_bytes(_xlsx())
    assert sniff_file(good, good.stat().st_size) == "xlsx"
    bomb = tmp_path / "b.bin"
    bomb.write_bytes(_xlsx({"xl/big.bin": b"0" * (4 * 1024 * 1024)}))
    import aiad.uploads.sniff as sniff

    original = sniff.MAX_UNPACKED_BYTES
    sniff.MAX_UNPACKED_BYTES = 1024 * 1024
    try:
        with pytest.raises(RejectedFileError):
            sniff_file(bomb, bomb.stat().st_size)
    finally:
        sniff.MAX_UNPACKED_BYTES = original
