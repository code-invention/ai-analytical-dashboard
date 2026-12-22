"""A sealed PKCE code verifier on the OAuth `state` row (AIAD-492, REQ-097, REQ-099).

ADR-009, Amendment 2026-12-17, item 5. `start` seals the verifier with the credentials key (AAD
`tenant_id:oauth_state:<source>`) and the callback reads it in the same DELETE that consumes the
`state`. The column is NULL for a provider without PKCE. Table grants and policies do not change.

Revision ID: 0063
Revises: 0062
"""

from alembic import op

revision = "0063"
down_revision = "0062"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE app.oauth_state ADD COLUMN code_verifier bytea")


def downgrade() -> None:
    op.execute("ALTER TABLE app.oauth_state DROP COLUMN IF EXISTS code_verifier")
