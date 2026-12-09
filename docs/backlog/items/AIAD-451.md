---
key: AIAD-451
type: bug
title: KPI with a team filter of two or more teams and no dimension counts a
  person in two of the teams twice
status: backlog
parent: AIAD-40
labels:
  - backend
  - risk:medium
estimate: S
---
Environment: code review of PR #370 (AIAD-194, head 5cc0f123); synthetic data. The root cause is in the query compiler on `development`.

## Steps to reproduce
1. Take a person who is a member of two teams, A and B.
2. Query a KPI (for example the hours KPI) with a widget filter `team` = A and B and no dimension.
3. Open the drill-down of the same widget (AIAD-194, `POST /api/query/drilldown`).

## Expected / Actual
Expected: the KPI is the sum of the drill-down records (REQ-028: the records explain the number).
Actual: the compiler sums the team rows, so the KPI counts the entries of the person once for team A and once for team B. The drill-down counts each entry once. The records do not add up to the KPI.

Suggested fix: count each record once when the team filter names more than one team (for example, filter on the set of persons of the selected teams instead of summing team rows), and add a `[REQ-028]` test with a person in two filtered teams. If the Tech Lead accepts the double count, write the case in the OpenAPI description of the drill-down instead.

Severity: minor (only a multi-team filter without a dimension; the drill-down itself is correct)

Linked story: AIAD-40, requirements: REQ-028

Source: PR #370 review (APPROVE on 5cc0f123), finding 3 (`backend/src/aiad/metrics/drilldown.py:44` on the PR branch). Not planned in a sprint (no brief; the Tech Lead plans it).

## Areas likely touched
- `backend/src/aiad/metrics/compiler.py` (team filter)
- `backend/tests/metrics/` (compiler tests), the drill-down tests of AIAD-194

## Dependencies
- AIAD-194

## Log
- 2026-12-09 (planner): created from the PR #370 review (finding 3)
