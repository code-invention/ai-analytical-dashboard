# AIAD-231: Accept ADR-014 and fix the open PR #8 review findings (cache, workflow handoff, ADR-010 wording)

**Story:** AIAD-76 · **Requirement IDs:** none (docs and decisions only) · **Labels:** docs · **Estimate:** S · **Sprint:** 1
**Risk:** risk:high — Changes the Production protection model (ADR-010, ADR-014). The PR merges only after the Tech Lead approves it on the code host (Gate 3 decision 8: the Tech Lead's merge).
**Depends on:** none
**Branch:** `docs/AIAD-231-accept-adr-014` off `development`
**ADRs:** ADR-010 (`project/decisions/adr-010-production-deploy-and-protection-on-github-free.md`), ADR-014 (`project/decisions/adr-014-tech-lead-approval-on-github-free.md`)

## Goal
The Tech Lead merged PR #8 on 2026-11-11 with four open review findings (review of 2026-11-11 11:59 UTC). This task records the acceptance, fixes the findings and applies the first rule edit.

| # | Finding | Action |
| --- | --- | --- |
| 1 | A Docker layer cache that Dev can write gets around the digest control | ADR-014 path "Build cache"; AIAD-111 constraint and Done-when |
| 2 | The workflow handoff to the Tech Lead is not in the briefs or the `/sprint` row | Handoff constraint in AIAD-106, 109, 111, 120, 187 and 214; `/sprint` row updated |
| 3 | The AIAD-111 log and the PR #8 body describe replaced controls | A new AIAD-111 log entry; PR #8 body corrected |
| 4 | No `date:`; `proposed` while in force; the follow-up is not tracked | `status: accepted`, `date`, `accepted_by`; this item |
| – | Open question: does the `review` job run hooks from the PR checkout? | New item AIAD-232 |
| – | IT Operations confirmed AIAD-100 (e-mail, 2026-11-11) | AIAD-100 to `done`; its `.env`/`deploy.sh` check moves to AIAD-112; the `--help` check is replaced by the written confirmation |

Tech Lead decision (2026-11-11): keep the IT Operations contract for Dev and Staging (`deploy <sha>`, `IMAGE_TAG`, AIAD-100). Only Production deploys by digest; the command is agreed with IT Operations in AIAD-216. ADR-014, ADR-010, AIAD-108, 110, 111, 112, 214 and 216, and the env-var table in `docs/architecture.md` §12 (`IMAGE_TAG`, `AIAD_WEB_DIGEST`, `AIAD_API_DIGEST`) follow this. The other architecture rows of ADR-014 stay for their own PR.

Rule edit applied here: ADR-010 (OQ-30 A, server-side controls, process controls, residual risk). The other rows of the ADR-014 table follow in their own PRs.

## Constraints
- Do not edit `CLAUDE.md`, the skills or `/sprint` in this PR (their own PRs).
- Do not edit approved gate files.
- One PR into `development`, Conventional Commits.

## Done when
- [ ] ADR-014 has `status: accepted`, `date` and `accepted_by`.
- [ ] Findings 1 to 4 are fixed as in the table.
- [ ] ADR-010 names the restricted agent token and the deploy by digest; it has no bot account.
- [ ] `backlog.mjs check`, `trace.mjs --phase 3`, `validate-project.mjs` and the script tests pass.
