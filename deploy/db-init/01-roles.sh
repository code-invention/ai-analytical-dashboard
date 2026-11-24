#!/bin/sh
# Runs at the first start of an empty data volume, as the PostgreSQL superuser. It is safe to
# run again (IT Operations runs it once on a database from before AIAD-114).
# Creates the login roles with passwords from the environment. Alembic (0001) creates
# the schemas and grants. The set_config revoke is repeated here because only a superuser
# can change privileges on a pg_catalog function. It also revokes TEMPORARY from PUBLIC.
set -eu

: "${AIAD_OWNER_DB_PASSWORD:?}" "${AIAD_APP_DB_PASSWORD:?}"
: "${AIAD_WORKER_DB_PASSWORD:?}"

# \getenv (psql 15+) keeps the passwords out of the process list.
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
-- A failing CREATE ROLE ... PASSWORD must not write the password to the server log.
SET log_min_error_statement = panic;
SET log_statement = 'none';
\getenv owner_pw AIAD_OWNER_DB_PASSWORD
\getenv app_pw AIAD_APP_DB_PASSWORD
\getenv worker_pw AIAD_WORKER_DB_PASSWORD
SELECT format('CREATE ROLE %I LOGIN BYPASSRLS PASSWORD %L', 'aiad_owner', :'owner_pw')
  WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'aiad_owner') \gexec
SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', 'aiad_app', :'app_pw')
  WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'aiad_app') \gexec
SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', 'aiad_worker', :'worker_pw')
  WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'aiad_worker') \gexec
-- aiad_ai has no login and no password: only aiad_app reaches it through SET ROLE.
SELECT 'CREATE ROLE aiad_ai NOLOGIN'
  WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'aiad_ai') \gexec
ALTER ROLE aiad_ai NOLOGIN PASSWORD NULL;
SELECT 'CREATE ROLE aiad_curated_owner NOLOGIN'
  WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'aiad_curated_owner') \gexec
GRANT aiad_ai TO aiad_app;
-- Lets the migration set default privileges for the curated view owner.
GRANT aiad_curated_owner TO aiad_owner;
SELECT format('ALTER DATABASE %I OWNER TO aiad_owner', current_database()) \gexec
SELECT format('REVOKE TEMPORARY ON DATABASE %I FROM PUBLIC', current_database()) \gexec
-- pgvector is not a trusted extension, so only a superuser can create it (migration 0004 needs it).
CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public;
REVOKE EXECUTE ON FUNCTION pg_catalog.set_config(text, text, boolean) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION pg_catalog.set_config(text, text, boolean)
  TO aiad_app, aiad_worker, aiad_owner;
SQL
