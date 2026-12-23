"""Grant checks (REQ-067, REQ-055, REQ-066): least privilege of the database roles."""

from collections.abc import Callable

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError

from isolation.support import SCHEMAS, relations, set_context

pytestmark = pytest.mark.integration

TABLE_PRIVILEGES = ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER")
WRITE = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
AUDIT_TABLE = "app.audit_event"
# The absence days of each person: the chat role has no grant on these views (migration 0071).
NOT_FOR_THE_CHAT = {"curated.v_absence_day", "curated.v_absence_daily"}


_COLUMN_LEVEL = ("SELECT", "INSERT", "UPDATE", "REFERENCES")
GRANTED = text(
    "SELECT p.priv, n.nspname || '.' || c.relname FROM pg_class c"
    " JOIN pg_namespace n ON n.oid = c.relnamespace,"
    " unnest(CAST(:privs AS text[])) AS p(priv)"
    " WHERE n.nspname = ANY(:s) AND c.relkind IN ('r', 'p', 'v', 'm')"
    " AND (has_table_privilege(:r, c.oid, p.priv)"
    "  OR (p.priv = ANY(CAST(:cols AS text[])) AND has_any_column_privilege(:r, c.oid, p.priv)))"
)


def _granted(engine: Engine, role: str) -> set[tuple[str, str]]:
    """Every (privilege, relation) the role holds, including PUBLIC, inheritance and columns."""
    with engine.connect() as conn:
        rows = conn.execute(
            GRANTED,
            {
                "r": role,
                "s": list(SCHEMAS),
                "privs": list(TABLE_PRIVILEGES),
                "cols": list(_COLUMN_LEVEL),
            },
        )
        return {(p, rel) for p, rel in rows}


@pytest.mark.req("REQ-067")
def test_req067_aiad_ai_has_select_on_curated_only(owner_engine: Engine) -> None:
    with owner_engine.connect() as conn:
        curated = {f"{r.schema}.{r.name}" for r in relations(conn) if r.schema == "curated"}
    granted = _granted(owner_engine, "aiad_ai")
    # Holds with or without curated relations: nothing outside curated, nothing but SELECT.
    assert {p for p, _ in granted} <= {"SELECT"}
    assert {rel for _, rel in granted if not rel.startswith("curated.")} == set()
    if not curated:
        pytest.skip("curated has no relations yet; the full grant match runs with the first view")
    assert NOT_FOR_THE_CHAT <= curated
    assert granted == {("SELECT", rel) for rel in curated - NOT_FOR_THE_CHAT}


@pytest.mark.req("REQ-067")
def test_req067_aiad_ai_has_no_schema_access_outside_curated(owner_engine: Engine) -> None:
    with owner_engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT s, has_schema_privilege('aiad_ai', s, 'USAGE'),"
                " has_schema_privilege('aiad_ai', s, 'CREATE') FROM unnest(CAST(:s AS text[])) AS s"
            ),
            {"s": [*SCHEMAS, "public"]},
        ).all()
    assert {s: (usage, create) for s, usage, create in rows} == {
        "raw": (False, False),
        "core": (False, False),
        "curated": (True, False),
        "app": (False, False),
        "agent": (False, False),
        "public": (False, False),
    }


@pytest.mark.req("REQ-067")
def test_req067_aiad_ai_has_no_sequence_function_or_database_privilege(
    owner_engine: Engine,
) -> None:
    with owner_engine.connect() as conn:
        sequences = [
            f"{r[0]}.{r[1]}"
            for r in conn.execute(
                text(
                    "SELECT n.nspname, c.relname FROM pg_class c JOIN pg_namespace n"
                    " ON n.oid = c.relnamespace WHERE c.relkind = 'S' AND n.nspname = ANY(:s)"
                ),
                {"s": list(SCHEMAS)},
            )
        ]
        usable = [
            s
            for s in sequences
            if conn.execute(
                text("SELECT has_sequence_privilege('aiad_ai', :s, 'USAGE, SELECT, UPDATE')"),
                {"s": s},
            ).scalar_one()
        ]
        functions = conn.execute(
            text(
                "SELECT n.nspname || '.' || p.proname FROM pg_proc p JOIN pg_namespace n"
                " ON n.oid = p.pronamespace WHERE n.nspname = ANY(:s)"
                " AND has_function_privilege('aiad_ai', p.oid, 'EXECUTE')"
            ),
            {"s": list(SCHEMAS)},
        ).all()
        database = conn.execute(
            text(
                "SELECT has_database_privilege('aiad_ai', current_database(), 'CREATE, TEMPORARY')"
            )
        ).scalar_one()
    assert usable == []
    assert functions == []
    assert database is False


@pytest.mark.req("REQ-067")
def test_req067_aiad_ai_cannot_read_a_core_table(
    engine_for: Callable[[str], Engine], seeded: list[str]
) -> None:
    with engine_for("aiad_app").connect() as conn:
        set_context(conn, "code-invention", "management", ai=True)
        with pytest.raises(DBAPIError, match="permission denied"):
            conn.execute(text("SELECT count(*) FROM core.client"))


@pytest.mark.req("REQ-067")
@pytest.mark.req("REQ-066")
def test_req067_aiad_ai_cannot_call_set_config(owner_engine: Engine) -> None:
    """Settings test: the AI role cannot change the tenant setting through set_config."""
    with owner_engine.connect() as conn:
        conn.execute(text("SET LOCAL ROLE aiad_ai"))
        with pytest.raises(DBAPIError, match="permission denied"):
            conn.execute(text("SELECT set_config('app.tenant_id', 'eval', true)"))


@pytest.mark.req("REQ-067")
@pytest.mark.parametrize("role", ["aiad_app", "aiad_worker"])
def test_req067_service_roles_have_no_ddl_or_superuser_rights(
    owner_engine: Engine, role: str
) -> None:
    with owner_engine.connect() as conn:
        row = conn.execute(
            text(
                "SELECT rolsuper, rolbypassrls, rolcreatedb, rolcreaterole FROM pg_roles"
                " WHERE rolname = :r"
            ),
            {"r": role},
        ).one()
        creates = conn.execute(
            text(
                "SELECT s FROM unnest(CAST(:s AS text[])) AS s"
                " WHERE has_schema_privilege(:r, s, 'CREATE')"
            ),
            {"r": role, "s": [*SCHEMAS, "public"]},
        ).all()
    assert tuple(row) == (False, False, False, False)
    assert creates == []


@pytest.mark.req("REQ-067")
def test_req067_aiad_app_cannot_write_raw_core_or_curated(owner_engine: Engine) -> None:
    granted = _granted(owner_engine, "aiad_app")
    writes = sorted(
        rel for p, rel in granted if p in WRITE and rel.split(".")[0] in {"raw", "core", "curated"}
    )
    assert writes == []


@pytest.mark.req("REQ-067")
def test_req067_aiad_app_reads_the_tenant_registry_only(owner_engine: Engine) -> None:
    granted = _granted(owner_engine, "aiad_app")
    for table in ("app.tenant", "app.tenant_group_map"):
        assert ("SELECT", table) in granted
        assert not {(p, table) for p in WRITE} & granted


@pytest.mark.req("REQ-055")
def test_req055_nobody_but_the_purge_function_changes_audit_rows(owner_engine: Engine) -> None:
    with owner_engine.connect() as conn:
        exists = conn.execute(
            text("SELECT to_regclass(:t) IS NOT NULL"), {"t": AUDIT_TABLE}
        ).scalar_one()
    if not exists:
        pytest.skip(
            f"{AUDIT_TABLE} does not exist yet (audit log task); this test runs once it does"
        )
    for role in ("aiad_app", "aiad_ai", "aiad_worker"):
        changes = {(p, AUDIT_TABLE) for p in ("UPDATE", "DELETE", "TRUNCATE")}
        assert not changes & _granted(owner_engine, role)
    granted = _granted(owner_engine, "aiad_app")
    assert {("INSERT", AUDIT_TABLE), ("SELECT", AUDIT_TABLE)} <= granted
