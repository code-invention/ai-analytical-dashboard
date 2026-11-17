"""SQL that emits the standard RLS policies for tenant tables (architecture 3.2)."""

TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
# A missing or empty app.roles gives no match, so Admin-only contexts see nothing (REQ-053).
MANAGEMENT = "'management' = ANY(string_to_array(current_setting('app.roles', true), ','))"
# aiad_curated_owner owns the curated views; they read these tables as that role.
READERS = "aiad_app, aiad_curated_owner"


def enable_forced_rls(table: str) -> list[str]:
    return [
        f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
        f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
    ]


def management_read_policy(table: str) -> str:
    return (
        f"CREATE POLICY tenant_management_read ON {table} FOR SELECT TO {READERS} "
        f"USING ({TENANT_MATCH} AND {MANAGEMENT})"
    )


def worker_policies(table: str) -> list[str]:
    """One policy per command for aiad_worker: tenant match only, no FOR ALL."""

    def head(command: str) -> str:
        return f"CREATE POLICY worker_{command.lower()} ON {table} FOR {command} TO aiad_worker"

    return [
        f"{head('SELECT')} USING ({TENANT_MATCH})",
        f"{head('INSERT')} WITH CHECK ({TENANT_MATCH})",
        f"{head('UPDATE')} USING ({TENANT_MATCH}) WITH CHECK ({TENANT_MATCH})",
        f"{head('DELETE')} USING ({TENANT_MATCH})",
    ]


def standard_policies(table: str) -> list[str]:
    return [*enable_forced_rls(table), management_read_policy(table), *worker_policies(table)]
