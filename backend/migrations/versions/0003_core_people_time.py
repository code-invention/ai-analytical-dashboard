"""Core tables for clients, projects, people, time and finance with RLS (architecture 3.1, 9).

Revision ID: 0003
Revises: 0002
"""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

# Parents first. Composite (tenant_id, id) foreign keys stop a child row from
# pointing at another tenant's parent.
TABLES = (
    "client",
    "project",
    "task",
    "person",
    "person_identity",
    "team",
    "team_member",
    "employment_contract",
    "absence",
    "time_entry",
    "budget",
    "invoice",
    "planned_billing",
    "internal_cost_rate",
)

# Policy SQL is inline on purpose: a later code change must not alter what 0003 does.
TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
# A missing or empty app.roles gives no match, so Admin-only contexts see nothing (REQ-053).
MANAGEMENT = "'management' = ANY(string_to_array(current_setting('app.roles', true), ','))"

_TENANT = "tenant_id text NOT NULL CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id)"
_SRC = "source text NOT NULL, source_id text NOT NULL"
_ID = "id uuid PRIMARY KEY DEFAULT gen_random_uuid()"


def _fk(col: str, parent: str) -> str:
    return f"FOREIGN KEY (tenant_id, {col}) REFERENCES core.{parent} (tenant_id, id)"


_TABLES_SQL = f"""
CREATE TABLE core.client (
  {_ID}, {_TENANT}, {_SRC},
  name text NOT NULL, active boolean NOT NULL DEFAULT true,
  UNIQUE (tenant_id, id), UNIQUE (tenant_id, source, source_id)
);
CREATE TABLE core.project (
  {_ID}, {_TENANT}, {_SRC},
  client_id uuid, name text NOT NULL, status text, billable boolean NOT NULL DEFAULT true,
  start_date date, end_date date,
  UNIQUE (tenant_id, id), UNIQUE (tenant_id, source, source_id), {_fk("client_id", "client")}
);
CREATE TABLE core.task (
  {_ID}, {_TENANT}, {_SRC},
  project_id uuid NOT NULL, name text NOT NULL, billable boolean NOT NULL DEFAULT true,
  UNIQUE (tenant_id, id), UNIQUE (tenant_id, source, source_id), {_fk("project_id", "project")}
);
CREATE INDEX project_client_idx ON core.project (tenant_id, client_id);
CREATE INDEX task_project_idx ON core.task (tenant_id, project_id);
CREATE TABLE core.person (
  {_ID}, {_TENANT},
  name text NOT NULL, email text, active boolean NOT NULL DEFAULT true,
  UNIQUE (tenant_id, id)
);
CREATE TABLE core.person_identity (
  {_ID}, {_TENANT},
  person_id uuid NOT NULL, source text NOT NULL, external_id text NOT NULL, email text,
  manual_override boolean NOT NULL DEFAULT false,
  UNIQUE (tenant_id, source, external_id), {_fk("person_id", "person")}
);
CREATE INDEX person_identity_person_idx ON core.person_identity (tenant_id, person_id);
CREATE TABLE core.team (
  {_ID}, {_TENANT}, name text NOT NULL,
  UNIQUE (tenant_id, id), UNIQUE (tenant_id, name)
);
CREATE TABLE core.team_member (
  {_TENANT}, team_id uuid NOT NULL, person_id uuid NOT NULL,
  PRIMARY KEY (tenant_id, team_id, person_id),
  {_fk("team_id", "team")}, {_fk("person_id", "person")}
);
CREATE INDEX team_member_person_idx ON core.team_member (tenant_id, person_id);
CREATE TABLE core.employment_contract (
  {_ID}, {_TENANT}, {_SRC},
  person_id uuid NOT NULL, valid_from date NOT NULL, valid_to date,
  weekly_target_hours numeric(5, 2) NOT NULL CHECK (weekly_target_hours >= 0),
  CHECK (valid_to IS NULL OR valid_to >= valid_from),
  UNIQUE (tenant_id, source, source_id), {_fk("person_id", "person")}
);
CREATE INDEX employment_contract_person_idx ON core.employment_contract (tenant_id, person_id);
CREATE INDEX employment_contract_period_idx
  ON core.employment_contract (tenant_id, valid_from, person_id);
-- Dates only: no absence type is stored (REQ-077).
CREATE TABLE core.absence (
  {_ID}, {_TENANT}, {_SRC},
  person_id uuid NOT NULL, starts_on date NOT NULL, ends_on date NOT NULL,
  CHECK (ends_on >= starts_on),
  UNIQUE (tenant_id, source, source_id), {_fk("person_id", "person")}
);
CREATE INDEX absence_person_idx ON core.absence (tenant_id, person_id);
CREATE INDEX absence_period_idx ON core.absence (tenant_id, starts_on, person_id);
-- No description column: descriptions are fetched live (REQ-077).
CREATE TABLE core.time_entry (
  {_ID}, {_TENANT}, {_SRC},
  person_id uuid NOT NULL, project_id uuid NOT NULL, task_id uuid,
  entry_date date NOT NULL, hours numeric(6, 2) NOT NULL CHECK (hours >= 0),
  billable boolean NOT NULL,
  UNIQUE (tenant_id, source, source_id),
  {_fk("person_id", "person")}, {_fk("project_id", "project")}, {_fk("task_id", "task")}
);
CREATE INDEX time_entry_person_idx ON core.time_entry (tenant_id, person_id);
CREATE INDEX time_entry_task_idx ON core.time_entry (tenant_id, task_id);
CREATE INDEX time_entry_date_person_idx ON core.time_entry (tenant_id, entry_date, person_id);
CREATE INDEX time_entry_project_date_idx ON core.time_entry (tenant_id, project_id, entry_date);
CREATE TABLE core.budget (
  {_ID}, {_TENANT}, {_SRC},
  project_id uuid NOT NULL, budget_hours numeric(10, 2), budget_amount numeric(14, 2),
  currency text NOT NULL DEFAULT 'EUR',
  UNIQUE (tenant_id, source, source_id), {_fk("project_id", "project")}
);
CREATE INDEX budget_project_idx ON core.budget (tenant_id, project_id);
CREATE TABLE core.invoice (
  {_ID}, {_TENANT}, {_SRC},
  client_id uuid, project_id uuid, invoice_date date NOT NULL, due_date date,
  status text, net_amount numeric(14, 2) NOT NULL, currency text NOT NULL DEFAULT 'EUR',
  UNIQUE (tenant_id, source, source_id), {_fk("client_id", "client")},
  {_fk("project_id", "project")}
);
CREATE INDEX invoice_client_idx ON core.invoice (tenant_id, client_id);
CREATE INDEX invoice_project_idx ON core.invoice (tenant_id, project_id);
CREATE INDEX invoice_date_idx ON core.invoice (tenant_id, invoice_date);
CREATE TABLE core.planned_billing (
  {_ID}, {_TENANT}, {_SRC},
  project_id uuid NOT NULL, period_month date NOT NULL,
  amount numeric(14, 2) NOT NULL, currency text NOT NULL DEFAULT 'EUR',
  UNIQUE (tenant_id, source, source_id), {_fk("project_id", "project")}
);
CREATE INDEX planned_billing_project_idx ON core.planned_billing (tenant_id, project_id);
CREATE INDEX planned_billing_period_idx ON core.planned_billing (tenant_id, period_month);
-- Internal hourly cost for margin views, not a salary. Management-only read (REQ-053).
CREATE TABLE core.internal_cost_rate (
  {_ID}, {_TENANT},
  person_id uuid NOT NULL, valid_from date NOT NULL, valid_to date,
  hourly_cost numeric(10, 2) NOT NULL CHECK (hourly_cost >= 0),
  currency text NOT NULL DEFAULT 'EUR',
  CHECK (valid_to IS NULL OR valid_to >= valid_from),
  UNIQUE (tenant_id, person_id, valid_from), {_fk("person_id", "person")}
);
"""


def _policies(table: str) -> list[str]:
    def worker(command: str, clause: str) -> str:
        name = command.lower()
        return f"CREATE POLICY worker_{name} ON {table} FOR {command} TO aiad_worker {clause}"

    return [
        f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
        f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
        # Only the curated views read these tables (architecture 3.2/3.3); aiad_app has no
        # grant. Grants for aiad_worker and aiad_curated_owner come from the 0001 defaults.
        f"CREATE POLICY tenant_management_read ON {table} FOR SELECT "
        f"TO aiad_curated_owner USING ({TENANT_MATCH} AND {MANAGEMENT})",
        worker("SELECT", f"USING ({TENANT_MATCH})"),
        worker("INSERT", f"WITH CHECK ({TENANT_MATCH})"),
        worker("UPDATE", f"USING ({TENANT_MATCH}) WITH CHECK ({TENANT_MATCH})"),
        worker("DELETE", f"USING ({TENANT_MATCH})"),
    ]


def upgrade() -> None:
    op.execute(_TABLES_SQL)
    for table in TABLES:
        qualified = f"core.{table}"
        for statement in _policies(qualified):
            op.execute(statement)


def downgrade() -> None:
    for table in reversed(TABLES):
        op.execute(f"DROP TABLE IF EXISTS core.{table}")
