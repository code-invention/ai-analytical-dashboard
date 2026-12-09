"""Let an Admin delete a stored connector credential (AIAD-381, REQ-095, REQ-002).

0011 granted `aiad_app` SELECT, INSERT and UPDATE only. "Remove access" deletes the row, so
`aiad_app` gets DELETE and a policy with the same tenant and Admin predicates as 0011.
`aiad_worker` stays read-only. The policy SQL is inline: a later code change must not alter it.

Revision ID: 0046
Revises: 0045
"""

from alembic import op

revision = "0046"
down_revision = "0045"
branch_labels = None
depends_on = None

_TABLE = "app.connector_credential"
_TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
_ADMIN = "string_to_array(current_setting('app.roles', true), ',') && ARRAY['admin']"


def upgrade() -> None:
    op.execute(f"GRANT DELETE ON {_TABLE} TO aiad_app")
    op.execute(
        f"CREATE POLICY admin_delete ON {_TABLE} FOR DELETE TO aiad_app "
        f"USING (({_TENANT_MATCH} AND {_ADMIN}))"
    )


def downgrade() -> None:
    op.execute(f"DROP POLICY IF EXISTS admin_delete ON {_TABLE}")
    op.execute(f"REVOKE DELETE ON {_TABLE} FROM aiad_app")
