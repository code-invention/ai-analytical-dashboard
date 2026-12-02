"""Monthly AI token and cost caps per tenant, with RLS (REQ-060, REQ-081, ADR-006).

A null cap means no limit. Every role of the tenant reads its row, because the agent guard runs
for each user; only an Admin writes.

Revision ID: 0029
Revises: 0028
"""

from alembic import op

revision = "0029"
down_revision = "0028"
branch_labels = None
depends_on = None

# Policy SQL is inline on purpose: a later code change must not alter what 0029 does.
TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
ADMIN = "string_to_array(current_setting('app.roles', true), ',') && ARRAY['admin']"

_SQL = """
CREATE TABLE app.ai_cap (
  tenant_id text PRIMARY KEY CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id),
  monthly_token_cap bigint CHECK (monthly_token_cap > 0),
  monthly_cost_cap_usd numeric(14, 2) CHECK (monthly_cost_cap_usd > 0),
  updated_at timestamptz NOT NULL DEFAULT now()
);
"""


def upgrade() -> None:
    t = "app.ai_cap"
    op.execute(_SQL)
    op.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {t} FORCE ROW LEVEL SECURITY")
    op.execute(f"REVOKE ALL ON {t} FROM PUBLIC, aiad_app, aiad_worker, aiad_ai")
    op.execute(f"GRANT SELECT, INSERT, UPDATE ON {t} TO aiad_app")
    admin = f"({TENANT_MATCH} AND {ADMIN})"
    op.execute(f"CREATE POLICY app_select ON {t} FOR SELECT TO aiad_app USING ({TENANT_MATCH})")
    op.execute(f"CREATE POLICY admin_insert ON {t} FOR INSERT TO aiad_app WITH CHECK ({admin})")
    op.execute(
        f"CREATE POLICY admin_update ON {t} FOR UPDATE TO aiad_app"
        f" USING ({admin}) WITH CHECK ({admin})"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS app.ai_cap")
