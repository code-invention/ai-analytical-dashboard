"""Retention of the audit log and chat sessions (REQ-082, REQ-040, REQ-055). Synthetic data only."""

from collections.abc import AsyncIterator, Iterator
from typing import Any

import pytest
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from structlog.testing import capture_logs

from aiad.audit.retention import run_retention
from aiad.config import Settings
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_url

pytestmark = pytest.mark.integration

T1, T2 = "ret-one", "ret-two"
THREAD_TABLES = ("checkpoints", "checkpoint_blobs", "checkpoint_writes")


@pytest.fixture
def owner(migrated_url: str) -> Iterator[Engine]:  # noqa: F811
    engine = create_engine(migrated_url)
    _clean(engine)
    with engine.begin() as conn:
        for tenant in (T1, T2):
            conn.execute(
                text(
                    "INSERT INTO app.tenant (tenant_id, display_name, status, is_eval)"
                    " VALUES (:t, :t, 'live', false)"
                ),
                {"t": tenant},
            )
    yield engine
    _clean(engine)
    engine.dispose()


def _clean(engine: Engine) -> None:
    with engine.begin() as conn:
        for table in THREAD_TABLES:
            conn.execute(text(f"DELETE FROM agent.{table} WHERE thread_id LIKE 'ret-%'"))  # noqa: S608
        conn.execute(text("DELETE FROM app.chat_session WHERE tenant_id LIKE 'ret-%'"))
        conn.execute(text("DELETE FROM app.user_account WHERE tenant_id LIKE 'ret-%'"))
        conn.execute(text("DELETE FROM app.audit_event WHERE tenant_id LIKE 'ret-%'"))
        conn.execute(text("DELETE FROM app.tenant WHERE tenant_id LIKE 'ret-%'"))


@pytest.fixture
async def worker(migrated_url: str) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    engine = create_async_engine(role_url(migrated_url, "aiad_worker", "AIAD_WORKER_DB_PASSWORD"))
    yield engine
    await engine.dispose()


def _audit(owner: Engine, tenant: str, age_days: int) -> None:
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.audit_event (tenant_id, user_id, step_type, status, occurred_at)"
                " VALUES (:t, 'u', 'question', 'ok', now() - make_interval(days => :d))"
            ),
            {"t": tenant, "d": age_days},
        )


def _audit_ages(owner: Engine) -> list[tuple[str, int]]:
    with owner.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT tenant_id, extract(day FROM now() - occurred_at)::int FROM app.audit_event"
                " WHERE tenant_id LIKE 'ret-%' ORDER BY 1, 2"
            )
        )
        return [(r[0], r[1]) for r in rows]


def _session(owner: Engine, tenant: str, age_days: int) -> str:
    """One user, one chat session of the given age, and one checkpoint row per table."""
    with owner.begin() as conn:
        user = conn.execute(
            text(
                "INSERT INTO app.user_account (tenant_id, entra_object_id, display_name, email,"
                " roles) VALUES (:t, gen_random_uuid()::text, 'Test User', 'u@example.test',"
                " ARRAY['management']) RETURNING user_id"
            ),
            {"t": tenant},
        ).scalar_one()
        sid = conn.execute(
            text(
                "INSERT INTO app.chat_session (tenant_id, owner_id, created_at, updated_at)"
                " VALUES (:t, :u, now() - make_interval(days => :d),"
                " now() - make_interval(days => :d)) RETURNING id"
            ),
            {"t": tenant, "u": user, "d": age_days},
        ).scalar_one()
        thread = f"{tenant}:{user}:{sid}"
        conn.execute(
            text(
                "INSERT INTO agent.checkpoints (thread_id, checkpoint_id, checkpoint)"
                " VALUES (:th, 'c1', '{}')"
            ),
            {"th": thread},
        )
        conn.execute(
            text(
                "INSERT INTO agent.checkpoint_blobs (thread_id, channel, version, type)"
                " VALUES (:th, 'ch', '1', 'x')"
            ),
            {"th": thread},
        )
        conn.execute(
            text(
                "INSERT INTO agent.checkpoint_writes"
                " (thread_id, checkpoint_id, task_id, idx, channel, blob)"
                " VALUES (:th, 'c1', 't', 0, 'ch', '\\x00')"
            ),
            {"th": thread},
        )
    return thread


def _thread_rows(owner: Engine, thread: str) -> int:
    total = 0
    with owner.connect() as conn:
        for table in THREAD_TABLES:
            sql = f"SELECT count(*) FROM agent.{table} WHERE thread_id = :th"  # noqa: S608
            total += conn.execute(text(sql), {"th": thread}).scalar_one()
    return total


def _sessions(owner: Engine) -> int:
    with owner.connect() as conn:
        sql = "SELECT count(*) FROM app.chat_session WHERE tenant_id LIKE 'ret-%'"
        return int(conn.execute(text(sql)).scalar_one())


@pytest.mark.req("REQ-082")
async def test_req082_only_entries_older_than_the_limit_are_deleted_in_every_tenant(
    owner: Engine, worker: AsyncEngine
) -> None:
    for tenant in (T1, T2):
        _audit(owner, tenant, 366)
        _audit(owner, tenant, 364)
    result = await run_retention(worker, 365, 365)
    assert (result["audit"] or 0) >= 2
    # Deleted by age only: neither tenant keeps its 366-day entry, both keep the 364-day one.
    assert _audit_ages(owner) == [(T1, 364), (T2, 364)]


@pytest.mark.req("REQ-082")
async def test_req082_the_limit_comes_from_the_argument(owner: Engine, worker: AsyncEngine) -> None:
    _audit(owner, T1, 40)
    _audit(owner, T1, 20)
    await run_retention(worker, 30, 365)
    assert _audit_ages(owner) == [(T1, 20)]


@pytest.mark.req("REQ-082")
async def test_req082_only_the_worker_role_can_call_the_purge_functions(
    migrated_url: str,  # noqa: F811
    owner: Engine,
) -> None:
    _audit(owner, T1, 400)
    engine = create_engine(migrated_url)
    for role in ("aiad_app", "aiad_ai"):
        for call in ("app.purge_audit(365)", "app.purge_chat_sessions(365)"):
            with engine.connect() as conn:
                conn.execute(text(f"SET ROLE {role}"))
                with pytest.raises(DBAPIError, match="permission denied"):
                    conn.execute(text(f"SELECT {call}"))
    with engine.connect() as conn:
        conn.execute(text("SET ROLE aiad_worker"))
        conn.execute(text("SELECT app.purge_audit(365)"))
        conn.commit()
    engine.dispose()
    assert _audit_ages(owner) == []


@pytest.mark.req("REQ-082")
@pytest.mark.parametrize("function", ["purge_audit", "purge_chat_sessions"])
@pytest.mark.parametrize("days", [0, -1])
def test_req082_the_functions_refuse_a_zero_or_negative_limit(
    migrated_url: str,  # noqa: F811
    owner: Engine,
    function: str,
    days: int,
) -> None:
    _audit(owner, T1, 400)
    engine = create_engine(migrated_url)
    with engine.connect() as conn:
        conn.execute(text("SET ROLE aiad_worker"))
        with pytest.raises(DBAPIError, match="at least 1 day"):
            conn.execute(text(f"SELECT app.{function}(:d)"), {"d": days})  # noqa: S608
    engine.dispose()
    assert _audit_ages(owner) == [(T1, 400)]


@pytest.mark.req("REQ-082")
@pytest.mark.parametrize("name", ["audit_retention_days", "chat_retention_days"])
@pytest.mark.parametrize("value", [0, -5])
def test_req082_settings_reject_a_zero_or_negative_limit(name: str, value: int) -> None:
    with pytest.raises(ValueError, match="greater than or equal to 1"):
        Settings.model_validate({"aiad_env": "dev", name: value})


@pytest.mark.req("REQ-082")
def test_req082_settings_default_to_365_days() -> None:
    settings = Settings.model_validate({"aiad_env": "dev"})
    assert (settings.audit_retention_days, settings.chat_retention_days) == (365, 365)


@pytest.mark.req("REQ-082")
async def test_req082_the_job_refuses_a_zero_limit_before_it_deletes(
    owner: Engine, worker: AsyncEngine
) -> None:
    _audit(owner, T1, 400)
    with pytest.raises(ValueError, match="at least 1"):
        await run_retention(worker, 0, 365)
    assert _audit_ages(owner) == [(T1, 400)]


@pytest.mark.req("REQ-040")
async def test_req040_old_sessions_go_with_their_checkpoints_and_new_ones_stay(
    owner: Engine, worker: AsyncEngine
) -> None:
    old1 = _session(owner, T1, 366)
    old2 = _session(owner, T2, 400)
    fresh = _session(owner, T1, 364)
    result = await run_retention(worker, 365, 365)
    assert result["chat"] == 2
    assert _thread_rows(owner, old1) == 0
    assert _thread_rows(owner, old2) == 0
    assert _thread_rows(owner, fresh) == 3
    assert _sessions(owner) == 1


@pytest.mark.req("REQ-040")
async def test_req040_the_chat_and_audit_limits_are_separate(
    owner: Engine, worker: AsyncEngine
) -> None:
    thread = _session(owner, T1, 100)
    _audit(owner, T1, 100)
    await run_retention(worker, 365, 30)
    assert _thread_rows(owner, thread) == 0
    assert _audit_ages(owner) == [(T1, 100)]


@pytest.mark.req("REQ-082")
async def test_req082_the_job_also_purges_old_oauth_states(
    owner: Engine, worker: AsyncEngine
) -> None:
    with owner.begin() as conn:
        user = conn.execute(
            text(
                "INSERT INTO app.user_account (tenant_id, entra_object_id, display_name, email,"
                " roles) VALUES (:t, 'ret-oauth', 'Test User', 'u@example.test',"
                " ARRAY['admin']) RETURNING user_id"
            ),
            {"t": T1},
        ).scalar_one()
        conn.execute(
            text(
                "INSERT INTO app.web_session (session_hash, tenant_id, user_id, expires_at)"
                " VALUES (decode(repeat('aa', 32), 'hex'), :t, :u, now() + interval '1 hour')"
            ),
            {"t": T1, "u": user},
        )
        for n, age in (("01", "11 minutes"), ("02", "1 minute")):
            conn.execute(
                text(
                    "INSERT INTO app.oauth_state (state_hash, session_hash, tenant_id, source,"
                    " created_at) VALUES (decode(repeat(:n, 32), 'hex'),"
                    " decode(repeat('aa', 32), 'hex'), :t, 'notion', now() - CAST(:a AS interval))"
                ),
                {"n": n, "t": T1, "a": age},
            )
    result = await run_retention(worker, 365, 365)
    assert (result["oauth_state"] or 0) >= 1
    with owner.connect() as conn:
        left = conn.execute(
            text("SELECT count(*) FROM app.oauth_state WHERE tenant_id = :t"), {"t": T1}
        ).scalar_one()
    assert left == 1


@pytest.mark.req("REQ-082")
async def test_req082_a_failing_step_is_logged_and_the_others_still_run(
    owner: Engine, worker: AsyncEngine, monkeypatch: Any
) -> None:
    import aiad.audit.retention as module

    monkeypatch.setattr(module, "_PURGE_AUDIT", text("SELECT app.no_such_function(:days)"))
    thread = _session(owner, T1, 400)
    with capture_logs() as logs:
        result = await run_retention(worker, 365, 365)
    assert result["audit"] is None  # failed, not "nothing deleted"
    assert result["chat"] == 1
    assert _thread_rows(owner, thread) == 0  # the chat step still ran
    failed = [entry for entry in logs if entry["event"] == "retention_failed"]
    # Only the step and the error class: no SQL, no values (REQ-077)
    assert [{k: v for k, v in e.items() if k != "log_level"} for e in failed] == [
        {"event": "retention_failed", "step": "audit", "error_type": "ProgrammingError"}
    ]


@pytest.mark.req("REQ-040")
async def test_req040_a_session_held_by_a_request_is_not_deleted(
    owner: Engine, worker: AsyncEngine
) -> None:
    held = _session(owner, T1, 400)
    idle = _session(owner, T2, 400)
    held_id = held.rsplit(":", 1)[1]
    # An open request holds the row lock and has touched the session, not yet committed.
    with owner.connect() as request:
        request.execute(
            text("UPDATE app.chat_session SET updated_at = now() WHERE id = :i"), {"i": held_id}
        )
        locked = request.execute(
            text("SELECT count(*) FROM pg_locks WHERE locktype = 'transactionid' AND granted")
        ).scalar_one()
        assert locked >= 1
        result = await run_retention(worker, 365, 365)
        assert result["chat"] == 1  # only the idle session
        request.commit()
    assert _thread_rows(owner, held) == 3  # its checkpoints stay
    assert _thread_rows(owner, idle) == 0
    with owner.connect() as conn:
        left = conn.execute(
            text("SELECT count(*) FROM app.chat_session WHERE id = :i"), {"i": held_id}
        ).scalar_one()
    assert left == 1


@pytest.mark.req("REQ-082")
@pytest.mark.req("REQ-040")
def test_req082_the_purge_functions_are_definer_with_a_pinned_search_path(
    owner: Engine,
) -> None:
    with owner.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT p.proname, p.prosecdef, p.proconfig::text, pg_get_userbyid(p.proowner),"
                " has_function_privilege('public', p.oid, 'EXECUTE'),"
                " has_function_privilege('aiad_app', p.oid, 'EXECUTE'),"
                " has_function_privilege('aiad_worker', p.oid, 'EXECUTE')"
                " FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace"
                " WHERE n.nspname = 'app'"
                " AND p.proname IN ('purge_audit', 'purge_chat_sessions') ORDER BY 1"
            )
        ).all()
    assert [r[0] for r in rows] == ["purge_audit", "purge_chat_sessions"]
    for _, definer, config, owner_name, public, app, worker in rows:
        assert definer
        assert "search_path=pg_catalog, pg_temp" in config
        assert owner_name == "aiad_owner"
        assert (public, app, worker) == (False, False, True)


@pytest.mark.req("REQ-014")
async def test_req014_the_job_also_purges_webhook_deliveries_older_than_24_hours(
    owner: Engine, worker: AsyncEngine
) -> None:
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.webhook_delivery (tenant_id, source, delivery_id, received_at)"
                " VALUES (:t, 'jira', 'old', now() - interval '25 hours'),"
                " (:t, 'jira', 'new', now() - interval '1 hour')"
            ),
            {"t": T1},
        )
    result = await run_retention(worker, 365, 365)
    assert (result["webhook_delivery"] or 0) >= 1
    with owner.begin() as conn:
        left = (
            conn.execute(
                text("SELECT delivery_id FROM app.webhook_delivery WHERE tenant_id = :t"), {"t": T1}
            )
            .scalars()
            .all()
        )
        conn.execute(text("DELETE FROM app.webhook_delivery WHERE tenant_id = :t"), {"t": T1})
    assert left == ["new"]
