"""Session lookup with idle expiry and a last-seen touch; a session delete function for logout.

The lookup now takes the clock and the idle limit from the API, so the idle rule is testable with
a frozen clock. Same SECURITY DEFINER pattern as 0005: fixed search_path, EXECUTE only for aiad_app.

Also merges the two heads on development (0004 and 0005 both descend from 0003).

Revision ID: 0006
Revises: 0004, 0005
"""

from alembic import op

revision = "0006"
down_revision = ("0004", "0005")
branch_labels = None
depends_on = None

_OLD_LOOKUP = """
CREATE FUNCTION app.session_lookup(p_hash bytea)
RETURNS TABLE (out_tenant_id text, out_user_id uuid, out_roles text[])
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
  SELECT s.tenant_id, s.user_id, u.roles
  FROM app.web_session s
  JOIN app.user_account u ON u.tenant_id = s.tenant_id AND u.user_id = s.user_id
  WHERE s.session_hash = p_hash AND s.expires_at > now()
$$;
"""

# The UPDATE is the idle check: a session idle for p_idle_minutes or longer matches no row.
_LOOKUP = """
CREATE FUNCTION app.session_lookup(p_hash bytea, p_now timestamptz, p_idle_minutes int)
RETURNS TABLE (out_tenant_id text, out_user_id uuid, out_roles text[])
LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
  WITH touched AS (
    UPDATE app.web_session s SET last_seen_at = p_now
    WHERE s.session_hash = p_hash
      AND s.expires_at > p_now
      AND s.last_seen_at > p_now - make_interval(mins => p_idle_minutes)
    RETURNING s.tenant_id, s.user_id
  )
  SELECT t.tenant_id, t.user_id, u.roles
  FROM touched t
  JOIN app.user_account u ON u.tenant_id = t.tenant_id AND u.user_id = t.user_id
$$;
"""

_DELETE = """
CREATE FUNCTION app.session_delete(p_hash bytea)
RETURNS void
LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
  DELETE FROM app.web_session WHERE session_hash = p_hash
$$;
"""

_NEW = (
    "app.session_lookup(bytea, timestamptz, int)",
    "app.session_delete(bytea)",
)


def upgrade() -> None:
    op.execute("DROP FUNCTION app.session_lookup(bytea)")
    op.execute(_LOOKUP)
    op.execute(_DELETE)
    for signature in _NEW:
        op.execute(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {signature} TO aiad_app")


def downgrade() -> None:
    for signature in reversed(_NEW):
        op.execute(f"DROP FUNCTION IF EXISTS {signature}")
    op.execute(_OLD_LOOKUP)
    op.execute("REVOKE ALL ON FUNCTION app.session_lookup(bytea) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION app.session_lookup(bytea) TO aiad_app")
