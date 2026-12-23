"""The view curated.v_deal: one row per HubSpot deal, with names (AIAD-531, REQ-019, REQ-028).

The deal metrics of the widget compiler read it: they count deals and sum amounts, for all
deals or grouped by stage or by owner. The drill-down reads the same rows, so the records sum
to the figure. The view runs as aiad_curated_owner, so RLS of the core tables applies to that
owner: Management of the session tenant only. aiad_app and aiad_ai get SELECT from the default
privileges of migration 0001.

`stage_id` is a UUID made from the pipeline ID and the stage ID, because a HubSpot stage ID is
text and is unique in its pipeline only. The widget API takes a UUID as the key of a row.

Revision ID: 0067
Revises: 0066
"""

from alembic import op

revision = "0067"
down_revision = "0066"
branch_labels = None
depends_on = None

# View SQL is inline on purpose: a later code change must not alter what 0067 does.
_VIEW = """
CREATE VIEW curated.v_deal AS
SELECT d.tenant_id, d.id AS deal_id, d.name AS deal_name, d.status, d.amount, d.close_date,
       CASE WHEN d.stage IS NOT NULL
            THEN CAST(md5(concat_ws(':', d.pipeline, d.stage)) AS uuid) END AS stage_id,
       COALESCE(d.stage_label, d.stage) AS stage_name, d.stage_position,
       d.owner_id AS person_id, p.name AS person_name, p.name AS owner_name,
       c.name AS company_name, c.client_id
FROM core.deal d
LEFT JOIN core.person p ON p.tenant_id = d.tenant_id AND p.id = d.owner_id
LEFT JOIN core.company c ON c.tenant_id = d.tenant_id AND c.id = d.company_id
"""

_COMMENT = (
    "COMMENT ON VIEW curated.v_deal IS 'One row per HubSpot deal. status: open, won or lost,"
    " from the HubSpot closed flags. stage_name: the name of the stage in HubSpot, or the stage"
    " ID when the name is not stored. stage_position: the order of the stage in its pipeline."
    " person_name and owner_name: the deal owner. amount: in the currency of the deal.'"
)


def upgrade() -> None:
    op.execute("SET LOCAL ROLE aiad_curated_owner")
    op.execute(_VIEW)
    op.execute(_COMMENT)
    op.execute("RESET ROLE")


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS curated.v_deal")
