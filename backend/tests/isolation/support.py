"""Shared helpers of the isolation suite: relation list, role engines and the foreign-row check."""

from dataclasses import dataclass

from sqlalchemy import Connection, create_engine, text
from sqlalchemy.engine import Engine, make_url

from db.conftest import ROLE_PASSWORD_ENV

SCHEMAS = ("raw", "core", "curated", "app", "agent")
# Schemas whose tables hold business data (not app state or library tables).
BUSINESS_SCHEMAS = ("raw", "core", "curated")

LIST_RELATIONS = text(
    """
    SELECT n.nspname AS schema, c.relname AS name, c.relkind AS kind,
      EXISTS (SELECT 1 FROM pg_attribute a WHERE a.attrelid = c.oid AND a.attname = 'tenant_id'
              AND NOT a.attisdropped) AS has_tenant_id,
      EXISTS (SELECT 1 FROM pg_attribute a WHERE a.attrelid = c.oid AND a.attname = 'thread_id'
              AND NOT a.attisdropped) AS has_thread_id
    FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = ANY(:schemas) AND c.relkind IN ('r', 'p', 'v', 'm')
    ORDER BY n.nspname, c.relname
    """
)
# The table list comes from information_schema; pg_class adds the columns the checks need.
LIST_TABLES_INFO_SCHEMA = text(
    "SELECT table_schema, table_name FROM information_schema.tables"
    " WHERE table_schema = ANY(:schemas) AND table_type = 'BASE TABLE' ORDER BY 1, 2"
)


# The absence days of each person: the chat role has no grant on these views (migration 0071).
NOT_FOR_THE_CHAT = frozenset({"curated.v_absence_day", "curated.v_absence_daily"})

CAN_READ = (
    "SELECT has_schema_privilege(current_user, :s, 'USAGE')"
    " AND has_table_privilege(current_user, :r, 'SELECT')"
)


@dataclass(frozen=True)
class Relation:
    schema: str
    name: str
    kind: str
    has_tenant_id: bool
    has_thread_id: bool

    @property
    def qualified(self) -> str:
        return f'"{self.schema}"."{self.name}"'


def role_url(admin_url: str, role: str, password_env: str) -> str:
    url = make_url(admin_url).set(
        username=role, password=ROLE_PASSWORD_ENV[password_env], drivername="postgresql+psycopg"
    )
    return url.render_as_string(hide_password=False)


def role_engine(admin_url: str, role: str) -> Engine:
    """One pooled connection, so every transaction reuses it (the pool test needs that)."""
    password_env = f"AIAD_{role.removeprefix('aiad_').upper()}_DB_PASSWORD"
    return create_engine(
        role_url(admin_url, role, password_env), pool_size=1, max_overflow=0, pool_pre_ping=False
    )


def tenants(conn: Connection) -> list[str]:
    """The tenant list comes from app.tenant, so a new tenant is included (REQ-085)."""
    return [r[0] for r in conn.execute(text("SELECT tenant_id FROM app.tenant ORDER BY 1"))]


def relations(conn: Connection) -> list[Relation]:
    rows = conn.execute(LIST_RELATIONS, {"schemas": list(SCHEMAS)}).mappings()
    return [Relation(**row) for row in rows]


def base_tables(conn: Connection) -> list[Relation]:
    """Base tables of the five schemas, taken from information_schema."""
    listed = {tuple(r) for r in conn.execute(LIST_TABLES_INFO_SCHEMA, {"schemas": list(SCHEMAS)})}
    return [r for r in relations(conn) if (r.schema, r.name) in listed]


def set_context(conn: Connection, tenant: str, roles: str, *, ai: bool = False) -> None:
    conn.execute(
        text(
            "SELECT set_config('app.tenant_id', :t, true),"
            " set_config('app.user_id', 'isolation', true), set_config('app.roles', :r, true)"
        ),
        {"t": tenant, "r": roles},
    )
    if ai:
        conn.execute(text("SET LOCAL ROLE aiad_ai"))


def foreign_predicate(rel: Relation) -> str | None:
    if rel.has_tenant_id:
        return "tenant_id <> :t"
    if rel.has_thread_id:
        return "thread_id NOT LIKE :t || ':%'"
    return None


def check_tenant(
    conn: Connection,
    tenant: str,
    rels: list[Relation],
    expected_own: dict[str, int],
    cross_tenant: frozenset[str] = frozenset(),
) -> list[str]:
    """Return one problem line per relation that leaks a foreign row or hides an own row.

    Runs in the open transaction of the caller, which has set the context. A relation the
    current role cannot read is skipped: the grant tests own that question. `cross_tenant`
    names relations the role may read across tenants on purpose (aiad_worker on app.job).
    """
    problems: list[str] = []
    for rel in rels:
        can_read = conn.execute(text(CAN_READ), {"r": rel.qualified, "s": rel.schema}).scalar_one()
        if not can_read or f"{rel.schema}.{rel.name}" in cross_tenant:
            continue
        predicate = foreign_predicate(rel)
        if predicate is None:
            problems.append(f"{rel.schema}.{rel.name}: no tenant_id or thread_id column")
            continue
        sql = f"SELECT count(*) FROM {rel.qualified} WHERE {predicate}"  # noqa: S608
        foreign = conn.execute(text(sql), {"t": tenant}).scalar_one()
        if foreign:
            problems.append(f"{rel.schema}.{rel.name}: {foreign} foreign rows for {tenant}")
        own_expected = expected_own.get(f"{rel.schema}.{rel.name}")
        if own_expected is not None:
            own = conn.execute(text(f"SELECT count(*) FROM {rel.qualified}")).scalar_one()  # noqa: S608
            if own != own_expected:
                problems.append(f"{rel.schema}.{rel.name}: sees {own} of {own_expected} own rows")
    return problems
