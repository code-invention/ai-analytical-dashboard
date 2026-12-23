from collections.abc import Iterator

import pytest
from sqlalchemy import Connection, create_engine, inspect, text
from sqlalchemy.exc import IntegrityError, ProgrammingError

import aiad.model.raw  # noqa: F401  (registers raw.record in the metadata)
from aiad.model.app import Base

pytestmark = pytest.mark.integration

TABLES = (
    "raw.record",
    "core.company",
    "core.deal",
    "core.sprint",
    "core.issue",
    "core.issue_status_change",
    "core.document",
    "core.document_chunk",
    "core.dataset",
    "core.dataset_row",
    "core.source_ref",
    "core.link_suggestion",
    "core.work_item",
    "core.work_item_project",
)
NEVER_STORE = ("iban", "credit", "address", "birth", "salary", "absence_type", "description")
VECTOR = "[" + ",".join(["0.1"] * 1536) + "]"

# Synthetic rows only. PFX is replaced by a per-tenant prefix.
SEED = """
INSERT INTO core.client (id, tenant_id, source, source_id, name)
  VALUES ('PFX-0000-0000-0000-00000000c001', :t, 'moco', 'c1', 'Synthetic Client');
INSERT INTO core.project (id, tenant_id, source, source_id, client_id, name)
  VALUES ('PFX-0000-0000-0000-00000000b001', :t, 'moco', 'p1',
          'PFX-0000-0000-0000-00000000c001', 'Synthetic Project');
INSERT INTO raw.record (tenant_id, source, source_id, entity, payload, payload_hash)
  VALUES (:t, 'jira', 'r1', 'issue', '{"k": "SYN-1"}', 'hash1');
INSERT INTO core.company (id, tenant_id, source, source_id, name)
  VALUES ('PFX-0000-0000-0000-00000000f001', :t, 'hubspot', 'co1', 'Synthetic Company');
INSERT INTO core.person (id, tenant_id, name)
  VALUES ('PFX-0000-0000-0000-00000000d001', :t, 'Test Owner');
INSERT INTO core.deal (tenant_id, source, source_id, company_id, owner_id, name, pipeline)
  VALUES (:t, 'hubspot', 'd1', 'PFX-0000-0000-0000-00000000f001',
          'PFX-0000-0000-0000-00000000d001', 'Synthetic Deal', 'sales');
INSERT INTO core.sprint (id, tenant_id, source, source_id, project_id, name)
  VALUES ('PFX-0000-0000-0000-00000000a001', :t, 'jira', 's1',
          'PFX-0000-0000-0000-00000000b001', 'Sprint 1');
INSERT INTO core.issue (id, tenant_id, source, source_id, project_id, sprint_id, issue_key,
    status, created_at)
  VALUES ('PFX-0000-0000-0000-00000000a101', :t, 'jira', 'i1',
          'PFX-0000-0000-0000-00000000b001', 'PFX-0000-0000-0000-00000000a001', 'SYN-1',
          'Open', '2026-02-02T09:00:00Z');
INSERT INTO core.issue_status_change (tenant_id, source, source_id, issue_id, to_status,
    changed_at)
  VALUES (:t, 'jira', 'h1', 'PFX-0000-0000-0000-00000000a101', 'Done', '2026-02-03T09:00:00Z');
INSERT INTO core.document (id, tenant_id, source, source_id, title, client_id)
  VALUES ('PFX-0000-0000-0000-00000000a201', :t, 'teamos', 'pg1', 'Synthetic Page',
          'PFX-0000-0000-0000-00000000c001');
INSERT INTO core.document_chunk (tenant_id, source, source_id, document_id, chunk_index, content,
    embedding, client_id, doc_date)
  VALUES (:t, 'teamos', 'pg1#0', 'PFX-0000-0000-0000-00000000a201', 0, 'synthetic kickoff notes',
          'VECTOR', 'PFX-0000-0000-0000-00000000c001', '2026-02-02');
INSERT INTO core.dataset (id, tenant_id, name)
  VALUES ('PFX-0000-0000-0000-00000000a301', :t, 'Synthetic Upload');
INSERT INTO core.dataset_row (tenant_id, dataset_id, row_number, data)
  VALUES (:t, 'PFX-0000-0000-0000-00000000a301', 1, '{"col": 1}');
INSERT INTO core.source_ref (tenant_id, source, source_id, entity_type, entity_id)
  VALUES (:t, 'jira', 'p1', 'project', 'PFX-0000-0000-0000-00000000b001');
INSERT INTO core.link_suggestion (tenant_id, source, source_id, entity_type, entity_id,
    confidence, reason)
  VALUES (:t, 'hubspot', 'co1', 'client', 'PFX-0000-0000-0000-00000000c001', 0.9, 'same name');
INSERT INTO core.work_item (id, tenant_id, source, source_id, kind)
  VALUES ('PFX-0000-0000-0000-00000000a401', :t, 'asana', 'w1', 'default_task');
INSERT INTO core.work_item_project (tenant_id, work_item_id, project_id)
  VALUES (:t, 'PFX-0000-0000-0000-00000000a401', 'PFX-0000-0000-0000-00000000b001');
""".replace("'VECTOR'", "'" + VECTOR + "'")
SET_CONTEXT = "SELECT set_config('app.tenant_id', :t, true), set_config('app.roles', :r, true)"


def _tag(tenant: str) -> str:
    return "00000001" if tenant == "code-invention" else "00000002"


@pytest.fixture
def conn(migrated_url: str) -> Iterator[Connection]:
    """Superuser connection with synthetic rows for two tenants, always rolled back."""
    engine = create_engine(migrated_url)
    with engine.connect() as connection:
        for tenant in ("code-invention", "ew-tec"):
            for statement in SEED.replace("PFX", _tag(tenant)).split(";"):
                if statement.strip():
                    connection.execute(text(statement), {"t": tenant})
        yield connection
        connection.rollback()
    engine.dispose()


def _as(conn: Connection, role: str, tenant: str | None, roles: str = "") -> None:
    conn.execute(text(f"SET LOCAL ROLE {role}"))
    if tenant is not None:
        conn.execute(text(SET_CONTEXT), {"t": tenant, "r": roles})


def _as_owner(conn: Connection, tenant: str, roles: str) -> None:
    conn.execute(text("RESET ROLE"))
    conn.execute(text(SET_CONTEXT), {"t": tenant, "r": roles})
    conn.execute(text("SET LOCAL ROLE aiad_curated_owner"))


def _count(conn: Connection, table: str) -> int:
    count: int = conn.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()  # noqa: S608
    return count


@pytest.mark.req("REQ-016")
@pytest.mark.parametrize("table", TABLES)
def test_req016_new_tables_have_not_null_tenant_forced_rls_and_the_standard_policies(
    conn: Connection, table: str
) -> None:
    enabled, forced, not_null = conn.execute(
        text(
            "SELECT c.relrowsecurity, c.relforcerowsecurity,"
            " (SELECT a.attnotnull FROM pg_attribute a"
            "   WHERE a.attrelid = c.oid AND a.attname = 'tenant_id')"
            " FROM pg_class c WHERE c.oid = to_regclass(:t)"
        ),
        {"t": table},
    ).one()
    assert (enabled, forced, not_null) == (True, True, True)
    schema, name = table.split(".")
    rows = conn.execute(
        text(
            "SELECT policyname, cmd, roles::text FROM pg_policies"
            " WHERE schemaname = :s AND tablename = :t"
        ),
        {"s": schema, "t": name},
    ).all()
    assert {(r.policyname, r.cmd, r.roles) for r in rows} == {
        ("tenant_management_read", "SELECT", "{aiad_curated_owner}"),
        ("worker_select", "SELECT", "{aiad_worker}"),
        ("worker_insert", "INSERT", "{aiad_worker}"),
        ("worker_update", "UPDATE", "{aiad_worker}"),
        ("worker_delete", "DELETE", "{aiad_worker}"),
    }


@pytest.mark.req("REQ-016")
def test_req016_every_raw_and_core_table_has_not_null_tenant_id(conn: Connection) -> None:
    missing = conn.execute(
        text(
            "SELECT c.relnamespace::regnamespace::text || '.' || c.relname FROM pg_class c"
            " WHERE c.relkind = 'r' AND c.relnamespace::regnamespace::text IN ('raw', 'core')"
            " AND NOT EXISTS (SELECT 1 FROM pg_attribute a WHERE a.attrelid = c.oid"
            "   AND a.attname = 'tenant_id' AND a.attnotnull)"
        )
    ).scalars()
    assert list(missing) == []


@pytest.mark.req("REQ-016")
def test_req016_no_raw_or_core_policy_uses_cmd_all(conn: Connection) -> None:
    count = conn.execute(
        text("SELECT count(*) FROM pg_policies WHERE schemaname IN ('raw', 'core') AND cmd = 'ALL'")
    ).scalar_one()
    assert count == 0


@pytest.mark.req("REQ-016")
def test_req016_models_match_the_migrated_columns(conn: Connection) -> None:
    inspector = inspect(conn)
    models = {f"{t.schema}.{t.name}": t for t in Base.metadata.sorted_tables}
    assert set(TABLES) <= set(models)
    for name in TABLES:
        schema, table = name.split(".")
        db_columns = {c["name"] for c in inspector.get_columns(table, schema=schema)}
        assert {c.name for c in models[name].columns} == db_columns


@pytest.mark.req("REQ-021")
def test_req021_document_chunk_has_vector_1536_hnsw_and_gin_indexes(conn: Connection) -> None:
    column_type = conn.execute(
        text(
            "SELECT format_type(atttypid, atttypmod) FROM pg_attribute"
            " WHERE attrelid = 'core.document_chunk'::regclass AND attname = 'embedding'"
        )
    ).scalar_one()
    assert column_type == "vector(1536)"
    methods: dict[str, str] = dict(
        conn.execute(
            text(
                "SELECT i.indexname, am.amname FROM pg_indexes i"
                " JOIN pg_class c ON c.relname = i.indexname"
                " JOIN pg_am am ON am.oid = c.relam"
                " WHERE i.schemaname = 'core' AND i.tablename = 'document_chunk'"
            )
        ).all()
    )
    assert methods["document_chunk_embedding_idx"] == "hnsw"
    assert methods["document_chunk_tsv_idx"] == "gin"


@pytest.mark.req("REQ-021")
def test_req021_worker_stores_a_chunk_with_embedding_and_finds_it_by_text_and_vector(
    conn: Connection,
) -> None:
    _as(conn, "aiad_worker", "code-invention", "worker")
    hit = conn.execute(
        text(
            "SELECT source_id FROM core.document_chunk"
            " WHERE tsv @@ to_tsquery('simple', 'kickoff')"
            " ORDER BY embedding <=> CAST(:v AS vector) LIMIT 1"
        ),
        {"v": VECTOR},
    ).scalar_one()
    assert hit == "pg1#0"


@pytest.mark.req("REQ-053")
@pytest.mark.parametrize("table", TABLES)
def test_req053_only_management_context_reads_rows_through_the_owner_policy(
    conn: Connection, table: str
) -> None:
    for roles, expected_rows in (("admin", False), ("", False), ("management", True)):
        _as_owner(conn, "code-invention", roles)
        assert (_count(conn, table) >= 1) is expected_rows
    foreign = conn.execute(
        text(f"SELECT count(*) FROM {table} WHERE tenant_id <> 'code-invention'")  # noqa: S608
    ).scalar_one()
    assert foreign == 0


@pytest.mark.req("REQ-066")
@pytest.mark.parametrize("role", ["aiad_worker", "aiad_curated_owner"])
@pytest.mark.parametrize("table", TABLES)
def test_req066_no_tenant_set_reads_zero_rows(conn: Connection, role: str, table: str) -> None:
    _as(conn, role, None)
    assert _count(conn, table) == 0


@pytest.mark.req("REQ-066")
@pytest.mark.parametrize("table", TABLES)
def test_req066_app_role_has_no_direct_access(conn: Connection, table: str) -> None:
    _as(conn, "aiad_app", "code-invention", "management")
    with pytest.raises(ProgrammingError, match="permission denied"):
        _count(conn, table)


@pytest.mark.req("REQ-066")
@pytest.mark.parametrize("table", TABLES)
def test_req066_worker_reads_only_the_job_tenant(conn: Connection, table: str) -> None:
    _as(conn, "aiad_worker", "code-invention", "worker")
    assert _count(conn, table) == 1
    foreign = conn.execute(
        text(f"SELECT count(*) FROM {table} WHERE tenant_id <> 'code-invention'")  # noqa: S608
    ).scalar_one()
    assert foreign == 0


def _seed_insert(table: str) -> str:
    return next(stmt for stmt in SEED.split(";") if f"INSERT INTO {table} " in stmt).replace(
        "PFX", _tag("code-invention")
    )


@pytest.mark.req("REQ-066")
@pytest.mark.parametrize("table", TABLES)
def test_req066_worker_cannot_insert_into_another_tenant(conn: Connection, table: str) -> None:
    _as(conn, "aiad_worker", "code-invention", "worker")
    with pytest.raises(ProgrammingError, match="row-level security"):
        conn.execute(text(_seed_insert(table)), {"t": "ew-tec"})


@pytest.mark.req("REQ-066")
@pytest.mark.parametrize("table", TABLES)
def test_req066_worker_update_and_delete_skip_foreign_rows(conn: Connection, table: str) -> None:
    _as(conn, "aiad_worker", "code-invention", "worker")
    assert conn.execute(text(f"UPDATE {table} SET tenant_id = tenant_id")).rowcount == 1  # noqa: S608
    # Children come later in TABLES, so delete them first to satisfy the foreign keys.
    for child in reversed(TABLES[TABLES.index(table) :]):
        assert conn.execute(text(f"DELETE FROM {child}")).rowcount == 1  # noqa: S608
    conn.execute(text("RESET ROLE"))
    foreign = conn.execute(
        text(f"SELECT count(*) FROM {table} WHERE tenant_id = 'ew-tec'")  # noqa: S608
    ).scalar_one()
    assert foreign == 1


@pytest.mark.req("REQ-066")
@pytest.mark.parametrize(
    "statement",
    [
        "INSERT INTO core.issue (tenant_id, source, source_id, project_id, issue_key, status,"
        " created_at) VALUES ('code-invention', 'jira', 'x',"
        " '00000002-0000-0000-0000-00000000b001', 'SYN-9', 'Open', now())",
        "INSERT INTO core.deal (tenant_id, source, source_id, company_id, name) VALUES"
        " ('code-invention', 'hubspot', 'x', '00000002-0000-0000-0000-00000000f001', 'x')",
        "INSERT INTO core.deal (tenant_id, source, source_id, owner_id, name) VALUES"
        " ('code-invention', 'hubspot', 'y', '00000002-0000-0000-0000-00000000d001', 'x')",
        "INSERT INTO core.dataset_row (tenant_id, dataset_id, row_number, data) VALUES"
        " ('code-invention', '00000002-0000-0000-0000-00000000a301', 2, '{}')",
        "INSERT INTO core.work_item_project (tenant_id, work_item_id, project_id) VALUES"
        " ('code-invention', '00000001-0000-0000-0000-00000000a401',"
        " '00000002-0000-0000-0000-00000000b001')",
    ],
)
def test_req066_child_row_cannot_reference_another_tenants_parent(
    conn: Connection, statement: str
) -> None:
    with pytest.raises(IntegrityError):
        conn.execute(text(statement))


@pytest.mark.req("REQ-016")
def test_req016_duplicate_source_key_in_raw_record_is_rejected(conn: Connection) -> None:
    with pytest.raises(IntegrityError, match="record_tenant_id_source_entity_source_id_key"):
        conn.execute(text(_seed_insert("raw.record")), {"t": "code-invention"})


@pytest.mark.req("REQ-016")
def test_req016_link_suggestion_rejects_unknown_status_and_confidence_above_one(
    conn: Connection,
) -> None:
    base = (
        "INSERT INTO core.link_suggestion (tenant_id, source, source_id, entity_type, entity_id,"
        " confidence, reason, status) VALUES ('code-invention', 'x', 'x', 'client',"
        " '00000001-0000-0000-0000-00000000c001', {conf}, 'r', '{status}')"
    )
    for conf, status in ((0.5, "maybe"), (1.5, "pending")):
        with pytest.raises(IntegrityError, match="check constraint"):
            with conn.begin_nested():
                conn.execute(text(base.format(conf=conf, status=status)))


@pytest.mark.req("REQ-077")
def test_req077_no_never_store_column_exists_in_new_tables(conn: Connection) -> None:
    names = conn.execute(
        text(
            "SELECT table_schema || '.' || table_name || '.' || column_name"
            " FROM information_schema.columns"
            " WHERE table_schema IN ('raw', 'core') AND table_name = ANY(:t)"
        ),
        {"t": [t.split(".")[1] for t in TABLES]},
    ).scalars()
    assert [n for n in names if any(word in n for word in NEVER_STORE)] == []
