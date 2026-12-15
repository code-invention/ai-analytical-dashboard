"""Alert log: one row per connector for the failed-sync email (AIAD-209, REQ-063).

`app.alert_log` holds the last alert of each (tenant, source). The worker claims the right to send
with one atomic upsert on the primary key: the row lock makes two workers that fail at the same
time send one email. A claim is `pending`, then `sent` or `failed`; a `failed` row is open for the
next claim, so IT Operations still gets an email after a mail outage. The row holds the error
class only (no message text, no record content). Only aiad_worker reads and writes it.

Revision ID: 0055
Revises: 0054
"""

from alembic import op

revision = "0055"
down_revision = "0054"
branch_labels = None
depends_on = None

# Policy SQL is inline on purpose: a later code change must not alter what 0055 does.
TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"

_SQL = """
CREATE TABLE app.alert_log (
  tenant_id text NOT NULL CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id),
  source text NOT NULL CHECK (source <> ''),
  alerted_at timestamptz NOT NULL DEFAULT now(),
  error_class text NOT NULL CHECK (error_class <> ''),
  send_status text NOT NULL DEFAULT 'pending'
    CHECK (send_status IN ('pending', 'sent', 'failed')),
  PRIMARY KEY (tenant_id, source)
);
"""


def upgrade() -> None:
    op.execute(_SQL)
    op.execute("ALTER TABLE app.alert_log ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE app.alert_log FORCE ROW LEVEL SECURITY")
    using, check = f"USING ({TENANT_MATCH})", f"WITH CHECK ({TENANT_MATCH})"
    op.execute(f"CREATE POLICY worker_select ON app.alert_log FOR SELECT TO aiad_worker {using}")
    op.execute(f"CREATE POLICY worker_insert ON app.alert_log FOR INSERT TO aiad_worker {check}")
    op.execute(
        f"CREATE POLICY worker_update ON app.alert_log FOR UPDATE TO aiad_worker {using} {check}"
    )
    # No other role reads it. Default privileges of 0001 grant aiad_app; take them back.
    op.execute("REVOKE ALL ON app.alert_log FROM PUBLIC, aiad_app")
    op.execute("GRANT SELECT, INSERT, UPDATE ON app.alert_log TO aiad_worker")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS app.alert_log")
