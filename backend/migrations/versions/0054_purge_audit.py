"""Retention functions for the audit log and chat sessions (AIAD-208, REQ-082, REQ-040, REQ-055).

`app.purge_audit(days)` deletes audit entries older than `days`. `app.purge_chat_sessions(days)`
deletes chat sessions with no activity for `days`, and the agent checkpoints of those sessions.
Both are SECURITY DEFINER (owner aiad_owner, which bypasses row-level security), run over all
tenants and select by age only. Only aiad_worker may call them. The audit log stays append-only
for every other role. SQL is inline on purpose: a later code change must not alter what 0054 does.

Revision ID: 0054
Revises: 0053
"""

from alembic import op

revision = "0054"
down_revision = "0053"
branch_labels = None
depends_on = None

_AUDIT = "app.purge_audit(integer)"
_CHAT = "app.purge_chat_sessions(integer)"

_AUDIT_FN = """
CREATE FUNCTION app.purge_audit(p_days integer DEFAULT 365)
RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
  v_rows integer;
BEGIN
  IF p_days IS NULL OR p_days < 1 THEN
    RAISE EXCEPTION 'retention must be at least 1 day' USING ERRCODE = '22023';
  END IF;
  DELETE FROM app.audit_event WHERE occurred_at < now() - make_interval(days => p_days);
  GET DIAGNOSTICS v_rows = ROW_COUNT;
  RETURN v_rows;
END
$$;
"""

# The thread_id of the checkpoint tables is <tenant_id>:<owner_id>:<session_id> (0024).
# Widget proposals of a session go with it (foreign key, ON DELETE CASCADE).
_CHAT_FN = """
CREATE FUNCTION app.purge_chat_sessions(p_days integer DEFAULT 365)
RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
  v_rows integer;
  v_ids uuid[];
  v_threads text[];
  v_cutoff timestamptz;
BEGIN
  IF p_days IS NULL OR p_days < 1 THEN
    RAISE EXCEPTION 'retention must be at least 1 day' USING ERRCODE = '22023';
  END IF;
  v_cutoff := now() - make_interval(days => p_days);
  -- Lock the candidates; a session that a request holds is skipped and goes in the next run.
  SELECT array_agg(c.id), array_agg(c.tenant_id || ':' || c.owner_id::text || ':' || c.id::text)
    INTO v_ids, v_threads
    FROM (SELECT s.id, s.tenant_id, s.owner_id FROM app.chat_session s
          WHERE s.updated_at < v_cutoff FOR UPDATE SKIP LOCKED) c;
  IF v_ids IS NULL THEN
    RETURN 0;
  END IF;
  DELETE FROM agent.checkpoints WHERE thread_id = ANY (v_threads);
  DELETE FROM agent.checkpoint_blobs WHERE thread_id = ANY (v_threads);
  DELETE FROM agent.checkpoint_writes WHERE thread_id = ANY (v_threads);
  DELETE FROM app.chat_session WHERE id = ANY (v_ids) AND updated_at < v_cutoff;
  GET DIAGNOSTICS v_rows = ROW_COUNT;
  RETURN v_rows;
END
$$;
"""


def upgrade() -> None:
    for function, signature in ((_AUDIT_FN, _AUDIT), (_CHAT_FN, _CHAT)):
        op.execute(function)
        op.execute(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {signature} TO aiad_worker")


def downgrade() -> None:
    op.execute(f"DROP FUNCTION IF EXISTS {_CHAT}")
    op.execute(f"DROP FUNCTION IF EXISTS {_AUDIT}")
