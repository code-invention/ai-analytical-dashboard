# AIAD-230: Fix the open PR #6 review findings: risk labels, AIAD-197 checks, plan counts, spend note

**Story:** AIAD-91 · **Requirement IDs:** REQ-047, REQ-077, REQ-079 · **Labels:** docs · **Estimate:** S · **Sprint:** 1
**Risk:** risk:high — Changes the risk class of five tasks and the plan counts, and records the closure of AIAD-103 (the Tech Lead confirmation for personal data sent to the AI provider outside the EU). It changes no code, no workflow and no configuration. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** none
**Branch:** `docs/AIAD-230-pr6-review-followups` off `development`
**ADRs:** ADR-005 (`project/decisions/adr-005-ai-provider-and-model-layer.md`), ADR-008 (`project/decisions/adr-008-real-data-outside-production.md`)

## Goal
Fix the findings of the last PR #6 code review of 2026-11-11 08:35 UTC (the `claude` bot) that Gate 3 accepted as open (`project/decisions/gate-3.md`, Tech Lead notes). The approved Gate 3 pack does not change. The new counts go into `docs/plan.md` only.

| # | Finding | Action |
| --- | --- | --- |
| 1 | AIAD-197 sends upload samples to the AI provider but is `risk:medium`; Done when misses masking, the REQ-047 confirm/save step and the file deletion | Set `risk:high`. Add the Done when checks for masking, confirm/save and file deletion. |
| 2 | AIAD-193, AIAD-194 and AIAD-147 are APIs over per-person data but are `risk:medium` | Set `risk:high`, as for AIAD-182 and AIAD-184. |
| 3 | Gate 3 decision 8 has a Tech Lead answer in a pending pack | Skip. Gate 3 is approved; the Tech Lead recorded decision 8. |
| 4 | The size exemption is in the Tech Lead notes of a pending pack | Skip. Gate 3 is approved; the Tech Lead recorded the exemption. |
| 5 | AIAD-99 depends on ADR-014, which is not tracked | ADR-014 and its link from AIAD-99 come in a separate PR (PR #8). |
| 6 | AIAD-144 carries personal data to a non-EU provider but is `risk:medium` | Set `risk:high`. |
| 7 | Phase 3 spend is a lower bound, because the main session is not measured | Label the Phase 3 total in `docs/metrics.md` as a lower bound, and add the missing rows. |
| 8 | The synthetic-data requirement is traced to 118 tasks because every brief has the "synthetic data only" constraint | Fix only if `scripts/trace.mjs` can count only the "Requirement IDs" line without a script change. Otherwise note it on this item. |

## Context
- Files to change: `docs/tasks/AIAD-144.md`, `AIAD-147.md`, `AIAD-193.md`, `AIAD-194.md`, `AIAD-197.md`; the items with the same keys in `docs/backlog/items/`; `docs/backlog.md` (rendered); `docs/plan.md`; `docs/metrics.md`; `docs/traceability.md` (rendered).
- Review text: PR #6, comment "## Code review" of 2026-11-11 08:35 UTC (read-only, with the `code-host` skill).
- Risk rule: `CLAUDE.md`, section Risk (personal data is risk:high).
- Read first: `CLAUDE.md`, `project/project.yaml`, `project/decisions/gate-3.md`.

## Constraints
- Do not edit `project/decisions/gate-3.md`. It is approved.
- Do not change `scripts/`.
- Synthetic data only (ADR-008). No real record and no secret.
- One PR into `development`, Conventional Commits.

## AIAD-103 closure
This PR also records AIAD-103 as `done`. The Tech Lead confirmed on 2026-11-11 that the AIAD OpenAI project exists, the key is a project key, and data sharing for training is off. Two checks of AIAD-103 move to other tasks: the `store=false` check is a Done-when check with a payload test on AIAD-144, and AIAD-112 puts the key into the Dev and Staging `.env` (until then the key is in the password manager). PR #7 review finding 1.

## Out of scope
- ADR-014 itself (AIAD-99, its own branch and PR).
- Findings 3 and 4 (about the gate pack, which is approved).

## Done when
- [ ] AIAD-144, AIAD-147, AIAD-193, AIAD-194 and AIAD-197 have `risk:high` in the brief and the item, with a reason and the clause "Tech Lead approval on the code host (risk:high)".
- [ ] AIAD-197 Done when has checks for: never-store columns masked before the model call, the REQ-047 confirm and save step, dropped columns not loaded, and the original file deleted.
- [ ] `docs/plan.md` shows the new risk counts and lists the follow-up findings. The counts match `node scripts/backlog.mjs list`.
- [ ] `docs/metrics.md` labels the Phase 3 total as a lower bound.
- [ ] `node scripts/backlog.mjs check`, `node scripts/trace.mjs --phase 3`, `node scripts/validate-project.mjs` and `npm test --prefix scripts` pass.
- [ ] AIAD-144 has a `store=false` payload check in the brief and the item; the AIAD-103 log records where the key is.
- [ ] Item AIAD-230 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
