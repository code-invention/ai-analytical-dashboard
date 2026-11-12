#!/bin/sh
# Runs once, at the first start of an empty data volume, as the PostgreSQL superuser.
# Creates the login roles with passwords from the environment. Alembic (0001) creates
# the schemas and grants. The set_config revoke is repeated here because only a superuser
# can change privileges on a pg_catalog function.
set -eu

: "${AIAD_OWNER_DB_PASSWORD:?}" "${AIAD_APP_DB_PASSWORD:?}"
: "${AIAD_WORKER_DB_PASSWORD:?}" "${AIAD_AI_DB_PASSWORD:?}"

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -v owner_pw="$AIAD_OWNER_DB_PASSWORD" -v app_pw="$AIAD_APP_DB_PASSWORD" \
  -v worker_pw="$AIAD_WORKER_DB_PASSWORD" -v ai_pw="$AIAD_AI_DB_PASSWORD" <<'SQL'
CREATE ROLE aiad_owner LOGIN BYPASSRLS PASSWORD :'owner_pw';
CREATE ROLE aiad_app LOGIN PASSWORD :'app_pw';
CREATE ROLE aiad_worker LOGIN PASSWORD :'worker_pw';
CREATE ROLE aiad_ai LOGIN PASSWORD :'ai_pw';
CREATE ROLE aiad_curated_owner NOLOGIN;
GRANT aiad_ai TO aiad_app;
-- Lets the migration set default privileges for the curated view owner.
GRANT aiad_curated_owner TO aiad_owner;
SELECT format('ALTER DATABASE %I OWNER TO aiad_owner', current_database()) \gexec
REVOKE EXECUTE ON FUNCTION pg_catalog.set_config(text, text, boolean) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION pg_catalog.set_config(text, text, boolean)
  TO aiad_app, aiad_worker, aiad_owner;
SQL
