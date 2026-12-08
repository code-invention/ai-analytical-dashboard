---
key: AIAD-417
type: bug
title: "Close the two registry link races: a double link and an orphan link
  after a delete"
status: backlog
parent: AIAD-29
labels:
  - backend
  - risk:high
  - sprint-3
estimate: M
rank: 2914
---
Environment: dev; found in the review of PR #299 (AIAD-404, migration 0042), reproduced by the reviewer on Postgres 16

## Steps to reproduce
Race 1, double link:
1. Admin A confirms a pending link suggestion for the source record h3 to the client C2 (`core.admin_decide_link_suggestion`, migration 0027) and the transaction is still open. The same happens with "create a client from a source record" (`core.admin_create_registry_record`, migration 0030).
2. Admin B links the same source record h3 to the client C1 with `POST /api/admin/registry/clients/{id}/links` (`core.admin_link_registry_record`, migration 0042).

Race 2, orphan link:
1. Admin A links a source record to the client C1 and the transaction is still open.
2. Admin B deletes the client C1 (`core.admin_delete_registry_record`, migration 0030).

## Expected / Actual
Expected: one source record has at most one registry record of one type. No `core.source_ref` row points to a registry record that does not exist.

Actual, race 1: both calls return 0, and h3 is linked to C1 and to C2. Only `core.admin_link_registry_record` takes the advisory lock on tenant, type, source and source ID; the functions of 0027 and 0030 do not. Client 360 and the metrics then count the record under both clients.

Actual, race 2: the delete function runs `DELETE FROM core.source_ref` before it touches the registry row. Under READ COMMITTED it does not see the uncommitted link. It then waits on the `FOR KEY SHARE` lock of the link, and after the commit it deletes the client. The new `core.source_ref` row stays (`entity_id` has no foreign key). The source record leaves the list of unlinked records, and each new link returns "Already linked". No unlink function exists to repair it.

Fix direction: one new Alembic revision.
- `CREATE OR REPLACE` `core.admin_decide_link_suggestion` (accept branch) and `core.admin_create_registry_record` (source branch) so that they take the same lock as 0042: `pg_advisory_xact_lock(hashtextextended(concat_ws('|', 'link', tenant, type, source, source_id), 0))`. Add the "already linked" check to the accept branch.
- `CREATE OR REPLACE` `core.admin_delete_registry_record` so that it locks the registry row with `SELECT ... FOR UPDATE` before it deletes from `core.source_ref`.
- The downgrade restores the earlier function bodies.
- Tests at the database level with two connections: each race, with the second call waiting without a timeout and then finishing. Each test must fail without the fix.

Severity: major (wrong client totals or a record that an Admin cannot link again), but both races need two Admin actions on the same record within the same moment

Linked story: AIAD-29, requirements: REQ-017

Risk: risk:high (SECURITY DEFINER functions in a migration) · Estimate: M · Sprint: 3 (main session 2026-12-08, under the Tech Lead's standing authority; the Tech Lead can move it to sprint 2)

Source: PR #299 review, round 1 finding 3 and round 2 findings 1 and 2.

## Dependencies
- AIAD-404

## Log
- 2026-12-08 (orchestrator): created
