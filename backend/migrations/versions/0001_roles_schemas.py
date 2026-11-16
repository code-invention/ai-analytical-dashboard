"""Schemas, database roles and the set_config revoke (architecture section 3.3, ADR-003).

Revision ID: 0001
Revises:
"""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

SCHEMAS = ("raw", "core", "curated", "app", "agent")
RW = "SELECT, INSERT, UPDATE, DELETE"
SET_CONFIG = "pg_catalog.set_config(text, text, boolean)"

# Roles that already exist (deploy/db-init/01-roles.sh) are left alone.
_CREATE_ROLES = """
DO $$
DECLARE r record;
BEGIN
  FOR r IN SELECT * FROM (VALUES
    ('aiad_owner', 'LOGIN BYPASSRLS'),
    ('aiad_app', 'LOGIN'),
    ('aiad_worker', 'LOGIN'),
    ('aiad_ai', 'NOLOGIN'),
    ('aiad_curated_owner', 'NOLOGIN')) AS v(name, opts)
  LOOP
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r.name) THEN
      EXECUTE format('CREATE ROLE %I %s', r.name, r.opts);
    END IF;
  END LOOP;
  IF NOT pg_has_role('aiad_app', 'aiad_ai', 'MEMBER') THEN
    GRANT aiad_ai TO aiad_app;
  END IF;
  IF NOT pg_has_role('aiad_owner', 'aiad_curated_owner', 'MEMBER') THEN
    GRANT aiad_curated_owner TO aiad_owner;
  END IF;
END $$;
"""

# Fail fast: a non-superuser REVOKE on a pg_catalog function only warns. Without this
# check a missing revoke would leave the tenant settings open to aiad_ai.
_ASSERT_REVOKED = """
DO $$
BEGIN
  IF EXISTS (
    SELECT 1 FROM pg_proc p
    WHERE p.oid = 'pg_catalog.set_config(text, text, boolean)'::regprocedure
      AND (p.proacl IS NULL OR EXISTS (
        SELECT 1 FROM aclexplode(p.proacl) a
        WHERE a.grantee = 0 AND a.privilege_type = 'EXECUTE'))
  ) THEN
    RAISE EXCEPTION 'set_config is still executable by PUBLIC: run deploy/db-init/01-roles.sh';
  END IF;
END $$;
"""


# PUBLIC gets TEMPORARY on every database by default; aiad_ai must not create temp tables.
# The DB owner (aiad_owner) or a superuser can run this. deploy/db-init/01-roles.sh does the same.
# The downgrade does not re-grant it: the database-level hardening belongs to db-init.
_REVOKE_TEMPORARY = """
DO $$
BEGIN
  EXECUTE format('REVOKE TEMPORARY ON DATABASE %I FROM PUBLIC', current_database());
END $$;
"""
_FUNCTION_OWNERS = ("aiad_owner", "aiad_curated_owner")


def _default_privileges() -> list[str]:
    grants = []
    for owner in _FUNCTION_OWNERS:
        dp = f"ALTER DEFAULT PRIVILEGES FOR ROLE {owner}"
        # New curated objects: SELECT only for aiad_ai (REQ-067).
        grants.append(f"{dp} IN SCHEMA curated GRANT SELECT ON TABLES TO aiad_ai, aiad_app")
    dp = "ALTER DEFAULT PRIVILEGES FOR ROLE aiad_owner"
    grants += [
        f"{dp} IN SCHEMA raw GRANT {RW} ON TABLES TO aiad_worker",
        f"{dp} IN SCHEMA core GRANT {RW} ON TABLES TO aiad_worker",
        # The worker maintains the aggregate tables; curated views read them as aiad_curated_owner.
        f"{dp} IN SCHEMA curated GRANT {RW} ON TABLES TO aiad_worker",
        f"{dp} IN SCHEMA raw, core, curated, app GRANT SELECT ON TABLES TO aiad_curated_owner",
        f"{dp} IN SCHEMA app GRANT {RW} ON TABLES TO aiad_app",
        f"{dp} IN SCHEMA agent GRANT {RW} ON TABLES TO aiad_app",
        f"{dp} IN SCHEMA raw, core, curated, app, agent "
        "GRANT USAGE, SELECT ON SEQUENCES TO aiad_app, aiad_worker",
    ]
    # PUBLIC gets EXECUTE on new functions by default; remove it so aiad_ai cannot call them.
    grants += [
        f"ALTER DEFAULT PRIVILEGES FOR ROLE {owner} REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC"
        for owner in _FUNCTION_OWNERS
    ]
    return grants


def upgrade() -> None:
    op.execute(_CREATE_ROLES)
    for schema in SCHEMAS:
        op.execute(f"CREATE SCHEMA IF NOT EXISTS {schema} AUTHORIZATION aiad_owner")
        op.execute(f"REVOKE ALL ON SCHEMA {schema} FROM PUBLIC")
    # PG15+ still gives PUBLIC USAGE on public. Grant it back where needed (pgvector types, later).
    op.execute("REVOKE ALL ON SCHEMA public FROM PUBLIC")
    op.execute("GRANT USAGE ON SCHEMA curated TO aiad_ai")
    op.execute("GRANT USAGE ON SCHEMA app, core, curated, agent TO aiad_app")
    op.execute("GRANT USAGE ON SCHEMA raw, core, curated, app TO aiad_worker")
    op.execute("GRANT USAGE ON SCHEMA raw, core, app TO aiad_curated_owner")
    op.execute("GRANT USAGE, CREATE ON SCHEMA curated TO aiad_curated_owner")
    for statement in _default_privileges():
        op.execute(statement)
    op.execute(f"REVOKE EXECUTE ON FUNCTION {SET_CONFIG} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION {SET_CONFIG} TO aiad_app, aiad_worker, aiad_owner")
    op.execute(_REVOKE_TEMPORARY)
    op.execute(_ASSERT_REVOKED)


def downgrade() -> None:
    for owner in _FUNCTION_OWNERS:
        op.execute(
            f"ALTER DEFAULT PRIVILEGES FOR ROLE {owner} GRANT EXECUTE ON FUNCTIONS TO PUBLIC"
        )
    for schema in SCHEMAS:
        op.execute(f"DROP SCHEMA IF EXISTS {schema} RESTRICT")
