"""Employee, team lead and client read policies on the tables the curated views read.

REQ-054, REQ-066 (ADR-003, ADR-004). The roles stay inactive in v1: the tenant_group_map CHECK
allows only management and admin, and tenant_session() rejects these names. The policies are
permissive and OR-ed with the Management policy, so they add rows only for a context that
carries the role name and its scope setting (set by the test fixture, never by production code).

Revision ID: 0021
Revises: 0020
"""

from alembic import op

revision = "0021"
down_revision = "0020"
branch_labels = None
depends_on = None

# Policy SQL is inline on purpose: a later code change must not alter what 0021 does.
TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"


def _role(name: str) -> str:
    return f"'{name}' = ANY(string_to_array(current_setting('app.roles', true), ','))"


def _ids(setting: str) -> str:
    # A missing or empty setting gives a NULL array, so ANY() matches no row.
    return f"string_to_array(NULLIF(current_setting('{setting}', true), ''), ',')::uuid[]"


EMPLOYEE = (
    f"{_role('employee')} AND person_id = NULLIF(current_setting('app.person_id', true), '')::uuid"
)
TEAM_LEAD = _role("team_lead")
CLIENT = _role("client")
IN_TEAMS = f"team_id = ANY({_ids('app.team_ids')})"
IN_CLIENTS = f"client_id = ANY({_ids('app.client_ids')})"
TEAM_PEOPLE = f"person_id IN (SELECT person_id FROM core.team_member WHERE {IN_TEAMS})"  # noqa: S608
CLIENT_PROJECTS = f"project_id IN (SELECT id FROM core.project WHERE {IN_CLIENTS})"  # noqa: S608

# table -> (policy name, condition) in addition to the tenant match.
POLICIES = {
    "curated.agg_hours_daily": (
        ("employee_read", EMPLOYEE),
        ("team_lead_read", f"{TEAM_LEAD} AND {TEAM_PEOPLE}"),
        ("client_read", f"{CLIENT} AND {CLIENT_PROJECTS}"),
    ),
    "curated.agg_capacity_daily": (
        ("employee_read", EMPLOYEE),
        ("team_lead_read", f"{TEAM_LEAD} AND {TEAM_PEOPLE}"),
    ),
    "core.team_member": (
        ("employee_read", EMPLOYEE),
        ("team_lead_read", f"{TEAM_LEAD} AND {IN_TEAMS}"),
    ),
    "core.project": (("client_read", f"{CLIENT} AND {IN_CLIENTS}"),),
    "core.budget": (("client_read", f"{CLIENT} AND {CLIENT_PROJECTS}"),),
    "core.planned_billing": (("client_read", f"{CLIENT} AND {CLIENT_PROJECTS}"),),
    "core.invoice": (("client_read", f"{CLIENT} AND {IN_CLIENTS}"),),
    "core.client": (("client_read", f"{CLIENT} AND id = ANY({_ids('app.client_ids')})"),),
}


def upgrade() -> None:
    for table, policies in POLICIES.items():
        for name, condition in policies:
            op.execute(f"DROP POLICY IF EXISTS {name} ON {table}")
            op.execute(
                f"CREATE POLICY {name} ON {table} FOR SELECT TO aiad_curated_owner "
                f"USING ({TENANT_MATCH} AND {condition})"
            )


def downgrade() -> None:
    for table, policies in POLICIES.items():
        for name, _ in policies:
            op.execute(f"DROP POLICY IF EXISTS {name} ON {table}")
