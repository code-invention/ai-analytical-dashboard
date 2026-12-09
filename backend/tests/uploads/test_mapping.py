"""Column mapping of an upload: proposal, never-store masking, confirm and load (AIAD-197)."""

import asyncio
import io
import json
import uuid
from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from openpyxl import Workbook
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine

from aiad.agent.data_blocks import data_block
from aiad.ai_provider import ChatResult, ModelProviderError, Usage
from aiad.auth.csrf import CSRF_HEADER
from aiad.tenancy.context import TenantContext, tenant_session
from aiad.tenancy.worker import run_job
from aiad.uploads import mapping as m
from aiad.uploads.cleanup import purge_expired
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_url
from uploads.test_upload import OTHER, USER, T, _post, _stored, client_as

pytestmark = pytest.mark.integration

# Synthetic and clearly fake values.
CSV = (
    b"Name,IBAN,Geburtsdatum,Salary,Hours\n"
    b"Alpha Test,XX00 FAKE 0000 0001,1900-01-01,FAKE-SALARY-1,3.5\n"
    b"Beta Test,XX00 FAKE 0000 0002,1900-01-02,FAKE-SALARY-2,4\n"
)
FAKE_VALUES = ("XX00 FAKE 0000 0001", "1900-01-01", "FAKE-SALARY-1", "XX00 FAKE 0000 0002")
GOOD: dict[str, Any] = {
    "columns": [
        {"name": "person", "type": "text"},
        {"name": "iban", "type": "text"},
        {"name": "birthday", "type": "date"},
        {"name": "salary", "type": "number"},
        {"name": "hours", "type": "number"},
    ]
}


class FakeModel:
    def __init__(self, reply: str | Exception = "", engines: list[Any] | None = None) -> None:
        self.reply, self.engines = reply, engines
        self.calls: list[Any] = []
        self.checked_out: list[int] = []

    async def chat(self, messages: Sequence[Any], tools: Sequence[Any] = ()) -> ChatResult:
        self.calls.append(list(messages))
        if self.engines:
            self.checked_out.append(self.engines[0].pool.checkedout())
        if isinstance(self.reply, Exception):
            raise self.reply
        return ChatResult(self.reply, (), Usage(10, 5, Decimal("0.0001")))


@pytest.fixture
def db(migrated_url: str) -> Any:  # noqa: F811
    owner = create_engine(migrated_url)

    def clean() -> None:
        with owner.begin() as conn:
            conn.execute(text("DELETE FROM core.dataset_row"))
            conn.execute(text("DELETE FROM core.dataset"))
            conn.execute(text("DELETE FROM app.upload"))
            conn.execute(text("DELETE FROM app.audit_event WHERE tool_name = 'upload_mapping'"))

    clean()
    yield migrated_url
    clean()
    owner.dispose()


def _query(url: str, sql: str, **params: Any) -> list[Any]:
    engine = create_engine(url)
    with engine.connect() as conn:
        rows = list(conn.execute(text(sql), params).all())
    engine.dispose()
    return rows


def _confirm(columns: list[dict[str, Any]]) -> dict[str, Any]:
    return {"columns": columns}


KEEP: list[dict[str, Any]] = [
    {"index": 0, "name": "person", "type": "text"},
    {"index": 1, "drop": True},
    {"index": 2, "drop": True},
    {"index": 3, "drop": True},
    {"index": 4, "name": "hours", "type": "number"},
]


async def _upload(http: Any, data: bytes = CSV, name: str = "hours.csv") -> str:
    return str((await _post(http, name, data)).json()["id"])


@pytest.mark.req("REQ-047")
async def test_req047_the_proposal_names_and_types_every_column(db: str, tmp_path: Path) -> None:
    model = FakeModel(json.dumps(GOOD))
    async with client_as(db, tmp_path, provider=model) as http:
        upload = await _upload(http)
        body = (await http.get(f"/api/uploads/{upload}/mapping-proposal")).json()
    assert body["source"] == "model"
    assert [(c["name"], c["type"]) for c in body["columns"]] == [
        (c["name"], c["type"]) for c in GOOD["columns"]
    ]
    assert body["columns"][0]["header"] == "Name"
    audit = _query(
        db,
        "SELECT step_type, status, tokens_in FROM app.audit_event"
        " WHERE tool_name = 'upload_mapping'",
    )
    assert [tuple(r) for r in audit] == [("model_call", "ok", 10)]


@pytest.mark.req("REQ-077")
@pytest.mark.req("REQ-069")
async def test_req077_never_store_columns_warn_and_their_values_never_reach_the_model(
    db: str, tmp_path: Path
) -> None:
    model = FakeModel(json.dumps(GOOD))
    async with client_as(db, tmp_path, provider=model) as http:
        upload = await _upload(http)
        body = (await http.get(f"/api/uploads/{upload}/mapping-proposal")).json()
    flags = {c["header"]: c["neverStore"] for c in body["columns"]}
    assert flags == {
        "Name": False,
        "IBAN": True,
        "Geburtsdatum": True,
        "Salary": True,
        "Hours": False,
    }
    assert body["columns"][1]["warning"] == m.WARNING
    block = data_block(
        "upload",
        upload,
        {
            "header": ["Name", "IBAN", "Geburtsdatum", "Salary", "Hours"],
            "rows": [
                ["Alpha Test", "[masked]", "[masked]", "[masked]", "3.5"],
                ["Beta Test", "[masked]", "[masked]", "[masked]", "4"],
            ],
        },
    )
    assert model.calls == [
        [
            {"role": "system", "content": m.SYSTEM_PROMPT},
            {"role": "user", "content": f"{block}\nThe table has 5 columns."},
        ]
    ]
    assert not any(v in str(model.calls) for v in FAKE_VALUES)


@pytest.mark.req("REQ-047")
@pytest.mark.parametrize(
    "reply",
    [
        "not json",
        json.dumps({"columns": GOOD["columns"][:2]}),
        json.dumps({"columns": [{"name": "a", "type": "money"}] * 5}),
        json.dumps({"columns": [{"name": "a", "type": "text"}] * 5}),
        json.dumps({"columns": [{"name": "Bad Name!", "type": "text"}] * 5}),
        json.dumps({**GOOD, "tool_call": "drop table"}),
        ModelProviderError("down", 503, "APIStatusError"),
    ],
)
async def test_req047_a_bad_model_answer_falls_back_to_the_default(
    db: str, tmp_path: Path, reply: str | Exception
) -> None:
    async with client_as(db, tmp_path, provider=FakeModel(reply)) as http:
        upload = await _upload(http)
        response = await http.get(f"/api/uploads/{upload}/mapping-proposal")
    body = response.json()
    assert response.status_code == 200
    assert body["source"] == "default"
    assert "not available" in body["note"]
    assert [(c["name"], c["type"]) for c in body["columns"]] == [
        ("name", "text"),
        ("iban", "text"),
        ("geburtsdatum", "text"),
        ("salary", "text"),
        ("hours", "text"),
    ]


@pytest.mark.req("REQ-047")
async def test_req047_without_a_provider_the_default_mapping_is_returned(
    db: str, tmp_path: Path
) -> None:
    async with client_as(db, tmp_path) as http:
        upload = await _upload(http)
        body = (await http.get(f"/api/uploads/{upload}/mapping-proposal")).json()
    assert body["source"] == "default"


def _set_cost_cap(url: str, cap: str) -> None:
    owner = create_engine(url)
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.ai_cap (tenant_id, monthly_cost_cap_usd) VALUES (:t, :cap)"
                " ON CONFLICT (tenant_id) DO UPDATE SET monthly_cost_cap_usd = :cap"
            ),
            {"t": T, "cap": cap},
        )
        conn.execute(
            text(
                "INSERT INTO app.audit_event"
                " (tenant_id, user_id, step_type, tool_name, cost_usd, status)"
                " VALUES (:t, :u, 'model_call', 'upload_mapping_seed', 1, 'ok')"
            ),
            {"t": T, "u": USER},
        )
    owner.dispose()


def _clear_cap(url: str) -> None:
    owner = create_engine(url)
    with owner.begin() as conn:
        conn.execute(text("DELETE FROM app.ai_cap WHERE tenant_id = :t"), {"t": T})
        conn.execute(text("DELETE FROM app.audit_event WHERE tool_name = 'upload_mapping_seed'"))
    owner.dispose()


@pytest.mark.req("REQ-060")
@pytest.mark.req("REQ-081")
@pytest.mark.req("REQ-047")
async def test_req060_req081_a_reached_cap_gives_the_default_mapping_and_no_model_call(
    db: str, tmp_path: Path
) -> None:
    _set_cost_cap(db, "1")  # usage 1 of cap 1
    model = FakeModel(json.dumps(GOOD))
    try:
        async with client_as(db, tmp_path, provider=model) as http:
            upload = await _upload(http)
            response = await http.get(f"/api/uploads/{upload}/mapping-proposal")
    finally:
        _clear_cap(db)
    body = response.json()
    assert response.status_code == 200
    assert model.calls == []
    assert body["source"] == "default"
    assert "limit" in body["note"]
    assert [c["type"] for c in body["columns"]] == ["text"] * 5
    audit = _query(db, "SELECT 1 FROM app.audit_event WHERE tool_name = 'upload_mapping'")
    assert audit == []


@pytest.mark.req("REQ-060")
async def test_req060_a_cap_not_reached_keeps_the_model_path(db: str, tmp_path: Path) -> None:
    _set_cost_cap(db, "100")
    model = FakeModel(json.dumps(GOOD))
    try:
        async with client_as(db, tmp_path, provider=model) as http:
            upload = await _upload(http)
            body = (await http.get(f"/api/uploads/{upload}/mapping-proposal")).json()
    finally:
        _clear_cap(db)
    assert body["source"] == "model"
    assert len(model.calls) == 1


@pytest.mark.req("REQ-047")
async def test_req047_no_pooled_connection_is_held_while_the_model_runs(
    db: str, tmp_path: Path
) -> None:
    engines: list[Any] = []
    model = FakeModel(json.dumps(GOOD), engines)
    async with client_as(db, tmp_path, engines=engines, provider=model) as http:
        upload = await _upload(http)
        await http.get(f"/api/uploads/{upload}/mapping-proposal")
    assert model.checked_out == [0]


@pytest.mark.req("REQ-047")
async def test_req047_confirm_saves_the_changed_mapping_and_the_proposal_route_returns_it(
    db: str, tmp_path: Path
) -> None:
    async with client_as(db, tmp_path, provider=FakeModel(json.dumps(GOOD))) as http:
        upload = await _upload(http)
        first = await http.put(f"/api/uploads/{upload}/mapping", json=_confirm(KEEP))
        again = await http.put(f"/api/uploads/{upload}/mapping", json=_confirm(KEEP))
        saved = (await http.get(f"/api/uploads/{upload}/mapping-proposal")).json()
    assert first.status_code == 200
    assert first.json()["rows"] == 2
    assert again.status_code == 409
    assert saved["status"] == "loaded"
    assert saved["columns"] == first.json()["columns"]
    assert saved["columns"][0] == {"index": 0, "name": "person", "type": "text", "drop": False}
    assert saved["columns"][1] == {"index": 1, "drop": True}


@pytest.mark.req("REQ-077")
async def test_req077_dropped_columns_are_not_loaded_and_the_original_file_is_deleted(
    db: str, tmp_path: Path
) -> None:
    async with client_as(db, tmp_path) as http:
        upload = await _upload(http)
        assert len(_stored(tmp_path)) == 1
        response = await http.put(f"/api/uploads/{upload}/mapping", json=_confirm(KEEP))
    assert response.json()["fileDeleted"] is True
    assert _stored(tmp_path) == []
    rows = _query(db, "SELECT row_number, data FROM core.dataset_row ORDER BY row_number")
    assert [(r[0], r[1]) for r in rows] == [
        (1, {"person": "Alpha Test", "hours": 3.5}),
        (2, {"person": "Beta Test", "hours": 4.0}),
    ]
    assert not any(v in str(rows) for v in FAKE_VALUES)
    names = _query(db, "SELECT name, mapping FROM core.dataset")
    assert not any(v in str(names) for v in ("IBAN", "iban", "Salary", "salary"))
    state = _query(
        db, "SELECT status, file_deleted_at IS NOT NULL, dataset_id IS NOT NULL FROM app.upload"
    )
    assert [tuple(r) for r in state] == [("loaded", True, True)]


@pytest.mark.req("REQ-047")
async def test_req047_an_upload_without_a_confirmed_mapping_has_no_dataset(
    db: str, tmp_path: Path
) -> None:
    async with client_as(db, tmp_path, provider=FakeModel(json.dumps(GOOD))) as http:
        upload = await _upload(http)
        await http.get(f"/api/uploads/{upload}/mapping-proposal")
        assert _query(db, "SELECT count(*) FROM core.dataset")[0][0] == 0
        await http.put(f"/api/uploads/{upload}/mapping", json=_confirm(KEEP))
    assert _query(db, "SELECT count(*) FROM core.dataset")[0][0] == 1


@pytest.mark.req("REQ-047")
@pytest.mark.parametrize(
    "columns",
    [
        [{"index": 0, "name": "a", "type": "text"}],  # missing columns
        [{**c, "index": 0} for c in KEEP],  # repeated index
        [{**c, "name": "same"} if not c.get("drop") else c for c in KEEP],  # duplicate names
        [{**c, "type": "money"} if not c.get("drop") else c for c in KEEP],  # type not in list
        [{**c, "name": "Bad Name"} if not c.get("drop") else c for c in KEEP],
        [{"index": i, "drop": True} for i in range(5)],  # nothing kept
        [{"index": 0, "type": "text"}, *KEEP[1:]],  # kept without a name
    ],
)
async def test_req047_an_invalid_mapping_is_refused_and_loads_nothing(
    db: str, tmp_path: Path, columns: list[dict[str, Any]]
) -> None:
    async with client_as(db, tmp_path) as http:
        upload = await _upload(http)
        response = await http.put(f"/api/uploads/{upload}/mapping", json=_confirm(columns))
    assert response.status_code == 422
    assert _query(db, "SELECT count(*) FROM core.dataset")[0][0] == 0
    assert len(_stored(tmp_path)) == 1


@pytest.mark.req("REQ-047")
async def test_req047_a_failed_load_leaves_no_rows_and_keeps_the_file(
    db: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = m.iter_rows

    def failing(*args: Any) -> Any:
        for i, row in enumerate(real(*args)):
            if i == 3:
                raise RuntimeError("disk failed")
            yield row

    monkeypatch.setattr(m, "iter_rows", failing)
    monkeypatch.setattr(m, "BATCH", 2)
    data = b"name,hours\n" + b"".join(b"Row %d,1\n" % i for i in range(6))
    async with client_as(db, tmp_path) as http:
        upload = await _upload(http, data)
        body = _confirm([{"index": 0, "name": "n", "type": "text"}, {"index": 1, "drop": True}])
        with pytest.raises(RuntimeError):
            await http.put(f"/api/uploads/{upload}/mapping", json=body)
    assert _query(db, "SELECT count(*) FROM core.dataset_row")[0][0] == 0
    assert _query(db, "SELECT count(*) FROM core.dataset")[0][0] == 0
    assert [r[0] for r in _query(db, "SELECT status FROM app.upload")] == ["received"]
    assert len(_stored(tmp_path)) == 1


@pytest.mark.req("REQ-047")
async def test_req047_a_failed_file_delete_keeps_the_data_and_the_cleanup_removes_the_file(
    db: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real_unlink = Path.unlink

    def deny(self: Path, missing_ok: bool = False) -> None:
        if self.suffix == ".csv":
            raise PermissionError("denied")
        real_unlink(self, missing_ok=missing_ok)

    async with client_as(db, tmp_path) as http:
        upload = await _upload(http)
        monkeypatch.setattr(Path, "unlink", deny)
        response = await http.put(f"/api/uploads/{upload}/mapping", json=_confirm(KEEP))
        monkeypatch.undo()
    assert response.status_code == 200
    assert response.json()["fileDeleted"] is False
    assert _query(db, "SELECT count(*) FROM core.dataset_row")[0][0] == 2
    assert len(_stored(tmp_path)) == 1
    worker = create_async_engine(role_url(db, "aiad_worker", "AIAD_WORKER_DB_PASSWORD"))

    async def purge(session: Any) -> int:
        return await purge_expired(session, T, str(tmp_path))

    assert await run_job(worker, T, purge) == 1
    await worker.dispose()
    assert _stored(tmp_path) == []


@pytest.mark.req("REQ-047")
async def test_req047_a_load_of_many_rows_runs_in_batches(db: str, tmp_path: Path) -> None:
    data = b"name,hours\n" + b"".join(b"Row %d,%d\n" % (i, i) for i in range(2500))
    body = _confirm(
        [{"index": 0, "name": "n", "type": "text"}, {"index": 1, "name": "h", "type": "integer"}]
    )
    async with client_as(db, tmp_path) as http:
        upload = await _upload(http, data)
        response = await http.put(f"/api/uploads/{upload}/mapping", json=body)
    assert response.json()["rows"] == 2500
    rows = _query(db, "SELECT min(row_number), max(row_number), count(*) FROM core.dataset_row")
    assert tuple(rows[0]) == (1, 2500, 2500)


@pytest.mark.req("REQ-047")
async def test_req047_xlsx_cells_load_with_their_types(db: str, tmp_path: Path) -> None:
    book = Workbook()
    book.active.append(["Task", "Day", "Done", "Cost"])
    book.active.append(["Alpha", date(2001, 2, 3), True, 12.5])
    book.active.append([None, None, None, None])
    book.active.append(["Beta", "04.05.2001", "nein", "oops"])
    raw = io.BytesIO()
    book.save(raw)
    body = _confirm(
        [
            {"index": 0, "name": "task", "type": "text"},
            {"index": 1, "name": "day", "type": "date"},
            {"index": 2, "name": "done", "type": "boolean"},
            {"index": 3, "name": "cost", "type": "number"},
        ]
    )
    async with client_as(db, tmp_path) as http:
        upload = await _upload(http, raw.getvalue(), "plan.xlsx")
        response = await http.put(f"/api/uploads/{upload}/mapping", json=body)
    assert response.status_code == 200
    rows = [r[0] for r in _query(db, "SELECT data FROM core.dataset_row ORDER BY row_number")]
    assert rows == [
        {"task": "Alpha", "day": "2001-02-03", "done": True, "cost": 12.5},
        {"task": "Beta", "day": "2001-05-04", "done": False, "cost": None},
    ]


@pytest.mark.req("REQ-077")
async def test_req077_a_kept_never_store_column_is_warned_about_in_the_confirm(
    db: str, tmp_path: Path
) -> None:
    keep_all = [{"index": i, "name": f"c{i}", "type": "text"} for i in range(5)]
    async with client_as(db, tmp_path) as http:
        upload = await _upload(http)
        body = (await http.put(f"/api/uploads/{upload}/mapping", json=_confirm(keep_all))).json()
    assert [w["index"] for w in body["warnings"]] == [1, 2, 3]


@pytest.mark.req("REQ-047")
async def test_req047_another_tenant_gets_404_and_a_non_management_user_gets_403(
    db: str, tmp_path: Path
) -> None:
    async with client_as(db, tmp_path) as http:
        upload = await _upload(http)
    async with client_as(db, tmp_path, tenant=OTHER) as other:
        get = await other.get(f"/api/uploads/{upload}/mapping-proposal")
        put = await other.put(f"/api/uploads/{upload}/mapping", json=_confirm(KEEP))
    async with client_as(db, tmp_path, roles=("admin",)) as admin:
        denied = await admin.get(f"/api/uploads/{upload}/mapping-proposal")
    assert (get.status_code, put.status_code, denied.status_code) == (404, 404, 403)
    assert _query(db, "SELECT count(*) FROM core.dataset")[0][0] == 0


@pytest.mark.req("REQ-047")
async def test_req047_a_put_without_the_csrf_header_is_refused(db: str, tmp_path: Path) -> None:
    async with client_as(db, tmp_path) as http:
        upload = await _upload(http)
        http.headers.pop(CSRF_HEADER)
        response = await http.put(f"/api/uploads/{upload}/mapping", json=_confirm(KEEP))
    assert response.status_code == 403


@pytest.mark.req("REQ-077")
async def test_req077_aiad_app_has_no_table_grant_on_core_and_updates_four_upload_columns(
    db: str,
) -> None:
    checks = _query(
        db,
        "SELECT has_any_column_privilege('aiad_app', 'core.dataset_row', 'INSERT'),"
        " has_any_column_privilege('aiad_app', 'core.dataset', 'INSERT'),"
        " has_table_privilege('aiad_app', 'core.dataset_row', 'SELECT'),"
        " has_column_privilege('aiad_app', 'app.upload', 'size_bytes', 'UPDATE'),"
        " has_column_privilege('aiad_app', 'app.upload', 'mapping', 'UPDATE')",
    )
    assert tuple(checks[0]) == (False, False, False, False, True)


@pytest.mark.req("REQ-077")
@pytest.mark.parametrize("roles", [("admin",), ()])
async def test_req077_the_load_functions_refuse_a_caller_without_management(
    db: str, roles: tuple[str, ...]
) -> None:
    engine = create_async_engine(role_url(db, "aiad_app", "AIAD_APP_DB_PASSWORD"))
    with pytest.raises(DBAPIError, match="role management required"):
        async with tenant_session(engine, TenantContext(T, USER, roles)) as session:
            await session.execute(
                text("SELECT core.create_upload_dataset(gen_random_uuid(), 'x', '{}'::jsonb)")
            )
    await engine.dispose()


@pytest.mark.req("REQ-077")
@pytest.mark.parametrize(
    ("header", "flagged"),
    [
        ("IBAN", True),
        ("Kontonummer", True),
        ("Geburtsdatum", True),
        ("date of birth", True),
        ("Home Address", True),
        ("Adresse", True),
        ("Gehalt", True),
        ("Gehälter", True),
        ("Löhne", True),
        ("Straße", True),
        ("Wohnort", True),
        ("PLZ", True),
        ("\uff29\uff22\uff21\uff2e", True),  # fullwidth IBAN
        ("Abwesenheit", True),
        ("Fehlzeiten", True),
        ("Bankverbindung", True),
        ("Monthly salary", True),
        ("Name", False),
        ("Hours", False),
        ("Projekt", False),
    ],
)
def test_req077_never_store_names_in_german_and_english(header: str, flagged: bool) -> None:
    assert m.is_never_store(header) is flagged


@pytest.mark.req("REQ-047")
@pytest.mark.parametrize(
    ("value", "kind", "expected"),
    [
        ("12", "integer", 12),
        ("9007199254740993", "integer", 9007199254740993),
        ("12.0", "integer", 12),
        ("1_000", "integer", None),
        ("1_000", "number", None),
        ("3,5", "number", 3.5),
        ("3,5", "integer", None),
        ("1.000,5", "number", None),
        ("1,000.5", "number", None),
        ("1e999", "number", None),
        ("1,000", "number", None),
        ("1.000", "number", None),
        ("12.345.678", "integer", None),
        ("-1,000", "integer", None),
        ("1.500", "number", None),
        ("1,5", "number", 1.5),
        ("1000", "integer", 1000),
        (1.234, "number", 1.234),
        ("1e5000", "number", None),
        ("1e1000000", "number", None),
        ("-1e5000", "number", None),
        ("1e5000", "integer", None),
        ("1e1000000", "integer", None),
        ("-1e5000", "integer", None),
        ("9" * 4301, "number", None),
        ("9" * 4301, "integer", None),
        ("9223372036854775807", "integer", 9223372036854775807),
        ("9223372036854775808", "integer", None),
        ("1e19", "integer", None),
        ("2024-01-015", "date", None),
        ("2024-01-01 garbage", "date", None),
        ("2024-01-01 10:30:00", "date", "2024-01-01"),
        ("2024-01-01T10:30:00Z", "date", "2024-01-01"),
        ("03.02.2001 08:15", "date", "2001-02-03"),
        ("03.02.20011", "date", None),
        ("2024-02-30", "date", None),
        ("inf", "number", None),
        ("1.5", "integer", None),
        ("1.5", "number", 1.5),
        ("nan", "number", None),
        ("x", "number", None),
        ("Ja", "boolean", True),
        ("maybe", "boolean", None),
        ("2001-02-03", "date", "2001-02-03"),
        ("03.02.2001", "date", "2001-02-03"),
        ("soon", "date", None),
        ("  ", "text", None),
        (7, "text", "7"),
    ],
)
def test_req047_cells_convert_to_the_type_or_null(value: Any, kind: str, expected: Any) -> None:
    assert m.convert(value, kind) == expected  # type: ignore[arg-type]


def _fake_iban() -> str:
    # Built from parts, not a real account number.
    return "XX" + "00" + " " + "FAKE" + " " + "0000" + " " + "0002"


@pytest.mark.req("REQ-077")
@pytest.mark.req("REQ-069")
async def test_req077_german_headers_are_masked_before_the_model_call(
    db: str, tmp_path: Path
) -> None:
    header = "Gehälter,Straße,Wohnort,PLZ,\uff29\uff22\uff21\uff2e,Hours"
    data = (header + "\nFAKE-PAY-1,Fake Weg 1,Fakestadt,00000,FAKE-ACC-1,3\n").encode()
    model = FakeModel(
        json.dumps({"columns": [{"name": f"c{i}", "type": "text"} for i in range(6)]})
    )
    async with client_as(db, tmp_path, provider=model) as http:
        upload = await _upload(http, data)
        body = (await http.get(f"/api/uploads/{upload}/mapping-proposal")).json()
    assert [c["neverStore"] for c in body["columns"]] == [True] * 5 + [False]
    sent = str(model.calls)
    assert not any(v in sent for v in ("FAKE-PAY-1", "Fake Weg 1", "Fakestadt", "FAKE-ACC-1"))
    assert model.calls[0][1]["content"].count(m.MASK) == 5


@pytest.mark.req("REQ-077")
@pytest.mark.req("REQ-069")
async def test_req077_an_iban_shaped_value_is_masked_and_warned_under_a_neutral_header(
    db: str, tmp_path: Path
) -> None:
    value = _fake_iban()
    data = f"Konto,Hours\n{value},3\n".encode()
    model = FakeModel(json.dumps({"columns": [{"name": "k", "type": "text"}] * 2}))
    async with client_as(db, tmp_path, provider=model) as http:
        upload = await _upload(http, data)
        body = (await http.get(f"/api/uploads/{upload}/mapping-proposal")).json()
        put = await http.put(
            f"/api/uploads/{upload}/mapping",
            json=_confirm(
                [{"index": 0, "name": "konto", "type": "text"}, {"index": 1, "drop": True}]
            ),
        )
    assert [c["neverStore"] for c in body["columns"]] == [True, False]
    assert body["columns"][0]["warning"] == m.WARNING
    assert value not in str(model.calls)
    assert [w["index"] for w in put.json()["warnings"]] == [0]


@pytest.mark.req("REQ-047")
async def test_req047_numbers_load_exactly_and_a_decimal_comma_is_read(
    db: str, tmp_path: Path
) -> None:
    data = b"big;price;bad\n9007199254740993;3,5;1_000\n"
    columns = [
        {"index": 0, "name": "big", "type": "integer"},
        {"index": 1, "name": "price", "type": "number"},
        {"index": 2, "name": "bad", "type": "number"},
    ]
    async with client_as(db, tmp_path) as http:
        upload = await _upload(http, data)
        assert (
            await http.put(f"/api/uploads/{upload}/mapping", json=_confirm(columns))
        ).status_code == 200
    row = _query(db, "SELECT data::text FROM core.dataset_row")[0][0]
    assert json.loads(row) == {"big": 9007199254740993, "price": 3.5, "bad": None}
    assert "9007199254740993" in row


@pytest.mark.req("REQ-047")
async def test_req047_a_corrupt_xlsx_gives_422_in_both_routes(db: str, tmp_path: Path) -> None:
    async with client_as(db, tmp_path) as http:
        upload = await _upload(http, _real_xlsx(), "hours.xlsx")
        _stored(tmp_path)[0].write_bytes(b"PK\x03\x04 not a real workbook")
        get = await http.get(f"/api/uploads/{upload}/mapping-proposal")
        put = await http.put(f"/api/uploads/{upload}/mapping", json=_confirm(KEEP))
    assert (get.status_code, put.status_code) == (422, 422)


def _real_xlsx() -> bytes:
    book = Workbook()
    book.active.append(["a", "b"])
    book.active.append([1, 2])
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


@pytest.mark.req("REQ-047")
async def test_req047_a_model_answer_without_choices_gives_the_default_mapping(
    db: str, tmp_path: Path
) -> None:
    async with client_as(db, tmp_path, provider=FakeModel(IndexError("choices"))) as http:
        upload = await _upload(http)
        response = await http.get(f"/api/uploads/{upload}/mapping-proposal")
    assert response.status_code == 200
    assert response.json()["source"] == "default"


@pytest.mark.req("REQ-047")
async def test_req047_a_missing_file_gives_409_and_an_unreadable_file_gives_422(
    db: str, tmp_path: Path
) -> None:
    async with client_as(db, tmp_path) as http:
        gone = await _upload(http)
        broken = await _upload(http, b"x,y\n1,2\n", "other.csv")
        files = {p.name: p for p in _stored(tmp_path)}
        stored = {r[0]: r[1] for r in _query(db, "SELECT id::text, storage_name FROM app.upload")}
        files[stored[gone]].unlink()
        files[stored[broken]].write_bytes(b"")
        results = [
            (await http.get(f"/api/uploads/{gone}/mapping-proposal")).status_code,
            (await http.put(f"/api/uploads/{gone}/mapping", json=_confirm(KEEP))).status_code,
            (await http.get(f"/api/uploads/{broken}/mapping-proposal")).status_code,
            (await http.put(f"/api/uploads/{broken}/mapping", json=_confirm(KEEP))).status_code,
        ]
    assert results == [409, 409, 422, 422]


@pytest.mark.req("REQ-047")
async def test_req047_two_concurrent_confirms_load_once_and_the_second_gets_409(
    db: str, tmp_path: Path
) -> None:
    async with client_as(db, tmp_path) as http:
        upload = await _upload(http)
        url = f"/api/uploads/{upload}/mapping"
        first, second = await asyncio.gather(
            http.put(url, json=_confirm(KEEP)), http.put(url, json=_confirm(KEEP))
        )
    assert sorted((first.status_code, second.status_code)) == [200, 409]
    assert _query(db, "SELECT count(*) FROM core.dataset")[0][0] == 1
    assert _query(db, "SELECT count(*) FROM core.dataset_row")[0][0] == 2


@pytest.mark.req("REQ-077")
@pytest.mark.parametrize("roles", [("admin",), ()])
async def test_req077_load_dataset_rows_refuses_a_caller_without_management(
    db: str, roles: tuple[str, ...]
) -> None:
    engine = create_async_engine(role_url(db, "aiad_app", "AIAD_APP_DB_PASSWORD"))
    with pytest.raises(DBAPIError, match="role management required"):
        async with tenant_session(engine, TenantContext(T, USER, roles)) as session:
            await session.execute(
                text("SELECT core.load_dataset_rows(gen_random_uuid(), 0, '[]'::jsonb)")
            )
    await engine.dispose()


@pytest.mark.req("REQ-077")
@pytest.mark.parametrize(
    "call",
    [
        "core.create_upload_dataset(CAST(:d AS uuid), 'fake', '{}'::jsonb)",
        "core.load_dataset_rows(CAST(:d AS uuid), 0, '[{\"a\": 1}]')",
    ],
)
async def test_req077_the_load_functions_refuse_a_dataset_without_a_claimed_upload(
    db: str, call: str
) -> None:
    engine = create_async_engine(role_url(db, "aiad_app", "AIAD_APP_DB_PASSWORD"))
    context = TenantContext(T, USER, ("management",))
    try:
        with pytest.raises(DBAPIError, match="claimed upload"):
            async with tenant_session(engine, context) as session:
                await session.execute(text(f"SELECT {call}"), {"d": str(uuid.uuid4())})
    finally:
        await engine.dispose()
    assert _query(db, "SELECT count(*) FROM core.dataset")[0][0] == 0
    assert _query(db, "SELECT count(*) FROM core.dataset_row")[0][0] == 0


@pytest.mark.req("REQ-047")
async def test_req047_huge_numbers_load_as_null_and_the_confirm_answers_200(
    db: str, tmp_path: Path
) -> None:
    data = ("a;b;c\n1e5000;1e1000000;" + "9" * 4301 + "\n").encode()
    columns = [
        {"index": 0, "name": "a", "type": "integer"},
        {"index": 1, "name": "b", "type": "number"},
        {"index": 2, "name": "c", "type": "integer"},
    ]
    async with client_as(db, tmp_path) as http:
        upload = await _upload(http, data)
        response = await http.put(f"/api/uploads/{upload}/mapping", json=_confirm(columns))
    assert response.status_code == 200
    row = _query(db, "SELECT data::text FROM core.dataset_row")[0][0]
    assert json.loads(row) == {"a": None, "b": None, "c": None}


@pytest.mark.req("REQ-077")
async def test_req077_a_dropped_column_with_a_name_and_a_type_is_never_stored(
    db: str, tmp_path: Path
) -> None:
    columns = [
        {"index": 0, "name": "person", "type": "text"},
        {"index": 1, "name": "iban_dropped", "type": "text", "drop": True},
        {"index": 2, "name": "birthday_dropped", "type": "date", "drop": True},
        {"index": 3, "name": "salary_dropped", "type": "number", "drop": True},
        {"index": 4, "name": "hours", "type": "number"},
    ]
    async with client_as(db, tmp_path) as http:
        upload = await _upload(http)
        response = await http.put(f"/api/uploads/{upload}/mapping", json=_confirm(columns))
    assert response.status_code == 200
    stored = _query(db, "SELECT data::text FROM core.dataset_row")
    assert [json.loads(r[0]) for r in stored] == [
        {"person": "Alpha Test", "hours": 3.5},
        {"person": "Beta Test", "hours": 4},
    ]
    everything = str(
        _query(db, "SELECT mapping::text, name FROM core.dataset")
        + _query(db, "SELECT mapping::text FROM app.upload")
        + _query(db, "SELECT data::text FROM core.dataset_row")
        + [response.json()]
    )
    assert not any(v in everything for v in ("dropped", *FAKE_VALUES))


@pytest.mark.req("REQ-077")
async def test_req077_a_dropped_column_may_reuse_the_name_of_a_kept_column(
    db: str, tmp_path: Path
) -> None:
    columns: list[dict[str, Any]] = [
        {"index": 0, "name": "x", "type": "text", "drop": True},
        {"index": 4, "name": "x", "type": "number"},
        *({"index": i, "drop": True} for i in (1, 2, 3)),
    ]
    async with client_as(db, tmp_path) as http:
        upload = await _upload(http)
        response = await http.put(f"/api/uploads/{upload}/mapping", json=_confirm(columns))
    assert response.status_code == 200
    rows = [json.loads(r[0]) for r in _query(db, "SELECT data::text FROM core.dataset_row")]
    assert rows == [{"x": 3.5}, {"x": 4}]


@pytest.mark.req("REQ-047")
async def test_req047_a_file_removed_before_the_load_gives_409_and_no_dataset(
    db: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = m.read_sample

    def read_then_remove(path: Path, kind: str) -> m.Sample:
        sample = real(path, kind)
        path.unlink()
        return sample

    monkeypatch.setattr(m, "read_sample", read_then_remove)
    async with client_as(db, tmp_path) as http:
        upload = await _upload(http)
        response = await http.put(f"/api/uploads/{upload}/mapping", json=_confirm(KEEP))
    assert response.status_code == 409
    assert _query(db, "SELECT count(*) FROM core.dataset")[0][0] == 0
    assert [r[0] for r in _query(db, "SELECT status FROM app.upload")] == ["received"]


@pytest.mark.req("REQ-077")
async def test_req077_load_dataset_rows_refuses_an_overlapping_start_and_writes_nothing(
    db: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def keep_file(*_: Any) -> bool:  # the upload stays claimed, as before the file delete
        return False

    monkeypatch.setattr("aiad.uploads.confirm._delete_file", keep_file)
    async with client_as(db, tmp_path) as http:
        upload = await _upload(http)
        assert (
            await http.put(f"/api/uploads/{upload}/mapping", json=_confirm(KEEP))
        ).status_code == 200
    dataset = _query(db, "SELECT dataset_id::text FROM app.upload")[0][0]
    engine = create_async_engine(role_url(db, "aiad_app", "AIAD_APP_DB_PASSWORD"))
    try:
        with pytest.raises(DBAPIError, match="exist already"):
            async with tenant_session(engine, TenantContext(T, USER, ("management",))) as session:
                await session.execute(
                    text("SELECT core.load_dataset_rows(CAST(:d AS uuid), 0, '[{\"a\": 1}]')"),
                    {"d": dataset},
                )
    finally:
        await engine.dispose()
    assert _query(db, "SELECT count(*) FROM core.dataset_row")[0][0] == 2
