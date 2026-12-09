---
key: AIAD-417
type: bug
title: "Close the two registry link races: a double link and an orphan link
  after a delete"
status: done
parent: AIAD-29
labels:
  - backend
  - risk:high
  - sprint-3
estimate: M
rank: 2914
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/346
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

Actual, race 3, deadlock: when a pending link suggestion names the record, a link and a delete at the same time deadlock. The two functions take their locks in opposite orders (0042, about line 75, against 0030, about lines 229-233). The delete gets 40P01 and the Admin who deleted gets a 500. The data stays consistent. The reviewer reproduced it 5 of 5 times on Postgres 16. The `FOR UPDATE`-first fix below removes it.

Wrong code comment: the comment in `backend/migrations/versions/0042_admin_link_registry_record.py` (about lines 41-42) says that `FOR KEY SHARE` "makes a delete that starts after this point wait for this transaction". That is not enough: a delete that starts after the link's `FOR KEY SHARE` still runs its `DELETE FROM core.source_ref` first, does not see the uncommitted insert, and can leave an orphan row (race 2). The migration of this fix replaces the function, so correct the comment there. The test comment in `backend/tests/admin/test_registry.py` (about line 531) says it correctly.

Fix direction: one new Alembic revision.
- `CREATE OR REPLACE` `core.admin_decide_link_suggestion` (accept branch) and `core.admin_create_registry_record` (source branch) so that they take the same lock as 0042: `pg_advisory_xact_lock(hashtextextended(concat_ws('|', 'link', tenant, type, source, source_id), 0))`. Add the "already linked" check to the accept branch.
- `CREATE OR REPLACE` `core.admin_delete_registry_record` so that it locks the registry row with `SELECT ... FOR UPDATE` before it deletes from `core.source_ref`.
- The downgrade restores the earlier function bodies.
- Tests at the database level with two connections: each race, with the second call waiting without a timeout and then finishing. Each test must fail without the fix. Race 3: a link and a delete of a record that a pending suggestion names both finish, with no 40P01.

Severity: major (wrong client totals or a record that an Admin cannot link again), but both races need two Admin actions on the same record within the same moment

Linked story: AIAD-29, requirements: REQ-017

Risk: risk:high (SECURITY DEFINER functions in a migration) · Estimate: M · Sprint: 3 (main session 2026-12-08, under the Tech Lead's standing authority; the Tech Lead can move it to sprint 2)

Source: PR #299 review, round 1 finding 3, round 2 findings 1 and 2, and round 3 findings 2 and 3.

Planning (2026-12-09): brief `docs/tasks/AIAD-417.md` · ≈340 lines · ≈1.3M tokens. The comment in 0042 (lines 41-42) becomes true with the `FOR UPDATE` of the delete, so the fix does not replace `core.admin_link_registry_record` only for its comment; the new migration explains the lock order. If the PR passes 400 lines, split race 1 from races 2 and 3. Risk, requirements and estimate checked: no change.

## Areas likely touched
- `backend/migrations/versions/<NNNN>_registry_link_locks.py` (new; the next free revision, `/sprint` gives the number; AIAD-381 takes 0046): `CREATE OR REPLACE` of `core.admin_decide_link_suggestion`, `core.admin_create_registry_record` and `core.admin_delete_registry_record`.
- `backend/tests/admin/test_registry.py` (race tests; the existing lock-timeout test at about line 527 changes).
- `backend/src/aiad/admin/links.py` and `backend/tests/admin/test_links.py`: only if the accept branch needs the "already linked" 409 mapping.

## Dependencies
- AIAD-404

## Log
- 2026-12-08 (orchestrator): created
- 2026-12-09 (planner): body extended from the PR #299 review, round 3: race 3 (link and delete deadlock when a pending suggestion names the record) and the wrong code comment in migration 0042
- 2026-12-09 (planner): brief added; Areas likely touched, risk, estimate, requirements and dependencies checked (sprint-3 planning)
- 2026-12-09 (orchestrator): Moved to ready by hand: no open dependency, and promote handles only the type task.
- 2026-12-09 (orchestrator): backlog -> ready
- 2026-12-09 (backend-engineer): backlog -> in_progress
- 2026-12-09 (backend-engineer): in_progress -> in_review
- 2026-12-09 (orchestrator): in_review -> done
