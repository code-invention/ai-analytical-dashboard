"""When AIAD last reported each stored Jira account ID to Atlassian (AIAD-517, REQ-077, REQ-097).

Atlassian lets an app report one account once per cycle (7 days). The table holds the account ID
and the time of its last report. Only the worker reads and writes it.

Revision ID: 0064
Revises: 0063
"""

from alembic import op

revision = "0064"
down_revision = "0063"
branch_labels = None
depends_on = None

_TABLE = "app.jira_account_report"
# Policy SQL is inline on purpose: a later code change must not alter what this migration does.
_TENANT = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
_CLAUSES = {
    "SELECT": f"USING ({_TENANT})",
    "INSERT": f"WITH CHECK ({_TENANT})",
    "UPDATE": f"USING ({_TENANT}) WITH CHECK ({_TENANT})",
    "DELETE": f"USING ({_TENANT})",
}


def upgrade() -> None:
    op.execute(
        f"CREATE TABLE {_TABLE} ("
        " tenant_id text NOT NULL CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id),"
        " account_id text NOT NULL CHECK (account_id <> ''),"
        " reported_at timestamptz NOT NULL DEFAULT now(),"
        " PRIMARY KEY (tenant_id, account_id))"
    )
    op.execute(f"ALTER TABLE {_TABLE} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {_TABLE} FORCE ROW LEVEL SECURITY")
    for command, clause in _CLAUSES.items():
        op.execute(
            f"CREATE POLICY worker_{command.lower()} ON {_TABLE} FOR {command}"
            f" TO aiad_worker {clause}"
        )
    # Default privileges give aiad_app read and write on the schema `app`: the API needs neither.
    op.execute(f"REVOKE ALL ON {_TABLE} FROM aiad_app, aiad_worker")
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {_TABLE} TO aiad_worker")


def downgrade() -> None:
    op.execute(f"DROP TABLE IF EXISTS {_TABLE}")
