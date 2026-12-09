# Delivery metrics

Updated by `/status`, `/sprint-review` and the Orchestrator. Commands use GitHub (`gh`); `<start>` is the first day of the period.
Targets are filled in after the pilot.

## DORA delivery metrics

Definitions follow [DORA's software delivery metrics](https://dora.dev/guides/dora-metrics/). Before production exists, measure them on Staging.

| Period | Change lead time (median) | Deployment frequency (Dev / Staging / Prod) | Change fail rate | Failed deployment recovery time | Deployment rework rate |
| --- | --- | --- | --- | --- | --- |
| Sprint 1 (2026-11-11 to 2026-12-01) | 0.6 h PR open → merge (median, 110 PRs); no production yet | Dev 95 successful runs (≈32/week) / Staging 11 (≈4/week) / Prod 0 | Dev: 12 failed of 107 completed runs (≈11%); Staging: 3 failed of 14 (≈21%); failed runs, not an incident measure | not measured | 0 (no production) |
| Sprint 2 (2026-12-01 to 2026-12-09) | 0.65 h PR open → merge (median, 172 PRs); no production yet | Dev 106 successful deploy jobs (≈94/week) / Staging 0 (no Staging stack yet; 5 scheduled runs did the plan step only) / Prod 0 | Dev: 18 failed of 124 deploy jobs (≈15%), all in the evaluation step after the new version was up; failed jobs, not an incident measure | Dev deploy red for 6.1 h (2026-12-07, evaluation cases) and 0.5 h (2026-12-08, AI provider credit) | 0 (no production) |

The Sprint 2 row counts the `deploy` job of `deploy-dev.yml`, not the workflow run. Since AIAD-284 a run can be gate-only: of 174 runs after 2026-12-01 12:13 UTC, 50 had no deploy (42 gate-only, 7 stopped at the image scan, 1 failed at the gate). The Sprint 1 row counts workflow runs.

- **Change lead time:** time from a change being committed to it being deployed (to production; to Staging until production exists). Median, hours.
  `gh pr list --state merged --base development --search "merged:>=<start>" --json number,createdAt,mergedAt`, plus the deploy run that shipped it.
- **Deployment frequency:** deployments per week.
  `gh run list --workflow promote-staging.yml --status success --created ">=<start>" --json createdAt` (likewise `deploy-dev.yml` and `deploy-prod.yml`).
- **Change fail rate:** share of deployments that need immediate intervention afterwards (rollback, hotfix or incident).
- **Failed deployment recovery time:** time from a failed deployment to service being restored.
- **Deployment rework rate:** share of deployments that were unplanned and happened because of an incident in production (hotfix releases), out of all deployments.
- **Our extra signal, rework in the backlog:** bug items and `fix:` PRs linked to work marked done in the last 30 days. Useful during build, before there are production deployments.

## PR size

| Period | Merged PRs | Median changed lines | PRs over 400 lines |
| --- | --- | --- | --- |
| Sprint 1 (2026-11-11 to 2026-12-01) | 110 | 265 | 41 |
| Sprint 2 (2026-12-01 to 2026-12-09) | 172 | 396.5 | 84 |

`gh pr list --state merged --base development --search "merged:>=<start>" --json additions,deletions` (changed lines = additions + deletions).

## Tech Lead interventions

| Date | Phase | Agent | Intervention (what the Tech Lead changed) | Reason | Tokens |
| --- | --- | --- | --- | --- | --- |
| 2026-11-10 | 1 Discovery | product-analyst | futurebrains became a third tenant; rollout order (Code Invention first, then EW-Tec and futurebrains); legal-basis check for per-person data confirmed (OQ-22); spend recorded in tokens only | Business decisions of the Tech Lead | ≈170k (subagent) |
| 2026-11-10 | 1 Discovery | product-analyst | Answered OQ-01 (no written agreements), OQ-03, OQ-04, OQ-22 (lawful basis confirmed), OQ-43, OQ-44 (no change request, no dates); authorised PRD sections 6, 7, 9 | Business decisions of the Tech Lead | ≈201k (subagent) |
| 2026-11-16 | 4 Build (Sprint 1) | backend-engineer | OpenAI EU projects with the EU endpoint in every environment (ADR-005 amendment, AIAD-144) | EU-only AI processing | not measured |
| 2026-11-26 | 4 Build (Sprint 1) | planner | AIAD-102 no longer blocks the code of AIAD-132/134/136 (synthetic fixtures); Jira connector built but off | Unblock the sync work | not measured |
| 2026-11-26 | 4 Build (Sprint 1) | orchestrator | Metric rules for AIAD-140/142 (client booked hours = all hours; burn per project and client) | Business decisions of the Tech Lead | not measured |
| 2026-11-30 | 4 Build (Sprint 1) | orchestrator | Build-sprint cap 17M → 60M, then Sprint 1 only 80M (pause 64M) | Measured spend above the cap | not measured |
| 2026-11-30 | 4 Build (Sprint 1) | planner | MOCO scope narrowed to users, absences and time entries, per-tenant area config (Management) | Management decision | not measured |
| 2026-12-01 | 4 Build (Sprint 1) | orchestrator | Accepted the high-water mark rule for incremental syncs (AIAD-269) | Review finding on #122 | not measured |
| 2026-12-01 | 4 Build (Sprint 1) | devops-engineer | AIAD-252 option (a) started at once; AIAD-141 moved to Sprint 2 | Close Sprint 1 before the CVE exception expires | not measured |
| 2026-12-01 | 4 Build (Sprint 1) | planner | AIAD-276: the worker fails at start without valid AI settings | Fail fast | not measured |
| 2026-12-01 | 4 Build (Sprint 2) | main session | Every UI task uses the Code Invention design system in Claude Design (PR #139); the design tokens come first (AIAD-279) | Consistent and accessible UI (REQ-076) | not measured |
| 2026-12-02 | 4 Build (Sprint 2) | orchestrator | AIAD-157: option (a), AIAD registry clients and projects with their own API (AIAD-291). AIAD-165: one task with a name view, trigram matching only | Review finding on #158; `resolve_entity` had no names to read | not measured |
| 2026-12-03 | 4 Build (Sprint 2) | main session | Agents merge PRs of every risk label after the merge checklist, without a `Tech Lead: approve` comment. Tech Lead merge paths stay with the Tech Lead; `scripts/` is one of them (AIAD-294, AIAD-297, AIAD-306, AIAD-307) | The Tech Lead was the bottleneck for `risk:high` merges | not measured |
| 2026-12-04 | 4 Build (Sprint 2) | orchestrator | PR #203 commits the approval decision only. The worker resumes the turn through the job queue with the role `aiad_app` (AIAD-309, AIAD-312; ADR-003 and ADR-006 amendments) | #203 was blocked after 3 fix rounds on the graph resume | not measured |
| 2026-12-04 | 4 Build (Sprint 2) | planner | UI tasks from the design boards and real data on Dev go first (AIAD-313 to AIAD-327). Board screenshots are the reference. No Jira for Code Invention. Jira and HubSpot widgets stay hidden unless the source is connected | The pages looked like wireframes and showed little data | not measured |
| 2026-12-07 | 4 Build (Sprint 2) | orchestrator | Sprint 2 cap 60M → 80M (pause 64M) | Spend at ≈45M near the 48M pause, with tasks left | not measured |
| 2026-12-07 | 4 Build (Sprint 2) | main session | The evaluation fix goes first (AIAD-343): majority-of-3 judge and new rubrics. Merge only after 5 local runs at 10 of 10, which the Tech Lead ran | Every Dev deploy was red in the evaluation step | not measured |
| 2026-12-07 | 4 Build (Sprint 2) | planner | Data sources page: connector setup in the app for non-technical Admins, API key now and OAuth later (REQ-087 to REQ-097, PR #265). Mass-delete guard for the reconcile (AIAD-351, AIAD-352) | Admins cannot use the CLI; a wrong config could delete the records of a source | not measured |
| 2026-12-07 | 4 Build (Sprint 2) | main session | Sprint 2 pause 64M → 78M (cap stays 80M) | Spend at ≈63M; the approved data-sources plan (PR #265) needs ≈76M at its sprint-2 cut line | not measured |
| 2026-12-08 | 4 Build (Sprint 2) | main session | Sprint 2 cap 80M → 110M, pause 78M → 108M, cut line 76M → 106M | Spend at ≈71M; the Tech Lead keeps all planned and newly unblocked tasks in sprint 2 | not measured |
| 2026-12-08 | 4 Build (Sprint 2) | main session | Sprint 2 cap 110M → 120M, pause 108M → 118M, cut line 106M → 116M | Spend at ≈77.3M with 14 tasks left; the Tech Lead wants them merged on 2026-12-08 without a pause | not measured |
| 2026-12-08 | 4 Build (Sprint 2) | planner | Client 360 shows the full TeamOS project details in sprint 2 (AIAD-396 to AIAD-399, AIAD-408): all team rows, never the contact email | A TeamOS project row is a client engagement | not measured |
| 2026-12-08 | 4 Build (Sprint 2) | main session | Standing authority: finish the last 14 sprint-2 tasks without waiting for answers. The #283 checklist miss is accepted as merged. `app.prebuilt_dashboard_count()` may be granted to `aiad_app` (#293) | Close sprint 2 without the Tech Lead as the bottleneck | not measured |
| 2026-12-09 | 4 Build (Sprint 2) | main session | Sprint 2 closed without AIAD-141 (parked, no sprint label) | AIAD-141 waits for the MOCO scope decision (AIAD-265) | not measured |
| 2026-12-09 | 4 Build (Sprint 3) | main session | Sprint 3 cap 60M → 90M, pause 48M → 88M, cut line 86M | Spend at ≈7.1M with 12 tasks done; the Tech Lead wants every open sprint-3 task built in one continuous run | not measured |

## Token usage per phase and agent

The team records spend as token counts per phase and per agent. The project runs on the Claude subscription, and no cost command is available in this setup. So the USD value is not measurable, and this file shows no USD figure. The token counts are a usage guardrail, not a bill.

| Phase | Agent | Sessions | Tokens | Notes |
| --- | --- | --- | --- | --- |
| 1 Discovery | product-analyst (Opus) | 1 | 160,411 (subagent) | First Discovery pass, 2026-11-09 |
| 1 Discovery | orchestrator | 1 | ≈102k | Kickoff, open-question updates for PRD commit 5c81602, gate pack |
| 1 Discovery | product-analyst (Opus) | 1 | ≈170k (subagent) | Tenant update for the Tech Lead's decisions of 2026-11-10 |
| 1 Discovery | product-analyst (Opus) | 1 | ≈201k (subagent) | Update for the Tech Lead's answers of 2026-11-10 |
| 2 Architecture | solution-architect (Opus) | 1 | 212,253 (subagent) | Architecture, ADR-001 to ADR-013, OpenAPI skeleton, cost estimate |
| 2 Architecture | devops-engineer (Sonnet) | 1 | 54,722 (subagent) | AIAD-98 trace.mjs fix |
| 2 Architecture | orchestrator | 1 | ≈110k | Briefs, verification, /analyze, Gate 2 pack |
| 2 Architecture | solution-architect (Opus) | 1 | 68,019 (subagent) | /fix-review PR #5 round 1 |
| 2 Architecture | solution-architect (Opus) | 1 | not reported | /fix-review PR #5 round 2, first run stopped without edits |
| 2 Architecture | solution-architect (Opus) | 1 | 50,239 (subagent) | /fix-review PR #5 round 2 |
| 2 Architecture | orchestrator | 1 | ≈120k | /fix-review PR #5 rounds 1–3: triage, merge, trace, replies |
| 2 Architecture | solution-architect (Opus) | 1 | ≈40k (subagent, estimate) | /fix-review PR #5 round 3 |
| 3 Planning | planner (Opus) | 1 | 296,682 (subagent) | 131 items AIAD-99 to AIAD-229, briefs, docs/plan.md |
| 3 Planning | orchestrator | 1 | ≈60k (estimate) | Branch set-up, planner brief, verification, /analyze, Gate 3 pack |
| 3 Planning | orchestrator | 1 | 135,303 (subagent) | /fix-review PR #6 round 1 (findings 1–7) |
| 3 Planning | main session | 1 | not measured | Gate 2 record, PR #6, ADR-014 draft (moved to its own PR), PR #6 review round 2 fixes |
| 3 Planning | main session | 1 | not measured | PR #6 review round 3 fixes, Gate 3 approval record (commit 00d9a80), merge of PR #6 |
| 4 Build (Sprint 0) | orchestrator (Opus) | 1 | ≈130k (estimate) | AIAD-230 PR #6 review follow-ups, ADR-014 v2 branch for AIAD-99, Sprint 0 status, 2026-11-11 |
| 4 Build (Sprint 0) | orchestrator (Opus) | 1 | ≈120k (estimate) | /fix-review round 1 on PR #7 (AIAD-230) and PR #8 (AIAD-99, ADR-014), 2026-11-11 |
| 4 Build (Sprint 1) | devops-engineer (Sonnet) | 1 | 83,461 (subagent) | AIAD-110 deploy script, local commit, 2026-11-12 |
| 4 Build (Sprint 1) | backend-engineer (Sonnet) | 1 | 102,322 (subagent) | AIAD-114 roles, schemas, set_config revoke, local commit, 2026-11-12 |
| 4 Build (Sprint 1) | orchestrator (Opus) | 1 | ≈60k (estimate) | AIAD-110/114 worktrees, AIAD-236 bookkeeping, verification, 2026-11-12 |
| 4 Build (Sprint 1) | backend-engineer (Sonnet) | 2 | 209,046 (subagent) | AIAD-116 (100,692) and AIAD-144 (108,354) first implementation, 2026-11-17 |
| 4 Build (Sprint 1) | backend-engineer (Sonnet) | 3 | 294,585 (subagent) | Review fixes: AIAD-116 (106,829), AIAD-144 (128,104 + 59,652), 2026-11-17 |
| 4 Build (Sprint 1) | code-reviewer (Opus) | 4 | 191,285 (subagent) | PR #47 and PR #48, two passes each, 2026-11-17 |
| 4 Build (Sprint 1) | code-reviewer (Opus) | 3 | 168,465 (subagent) | PR #49 (AIAD-246), three passes, 2026-11-17 |
| 4 Build (Sprint 1) | orchestrator (Opus) | 4 | 387,358 (subagent) | /sprint run for AIAD-116 and AIAD-144: pushes, PRs #47/#48, review loop, 2026-11-17 |
| 4 Build (Sprint 1) | main session | 1 | not measured | AIAD-246 (PR #49), OpenAI EU model research, PR #48 bookkeeping, 2026-11-17 |
| 4 Build (Sprint 1) | orchestrator (Opus) + subagents | 1 | ≈500k (estimate) | /sprint run on 2026-11-18 before the audit decision (PRs #50 to #53); reported by the main session |
| 4 Build (Sprint 1) | devops-engineer (Sonnet) | 1 | 55,194 (subagent) | AIAD-248 analysis: picomatch GHSA-fc5q-39xc-vjpf has no patched version; no change made, 2026-11-18 |
| 4 Build (Sprint 1) | code-reviewer (Opus) | 1 | 28,776 (subagent) | PR #51 (AIAD-117) check of d94dd8b and f53a406, 2026-11-18 |
| 4 Build (Sprint 1) | orchestrator (Opus) | 1 | ≈70k (estimate) | AIAD-248 item and brief, audit scope check, escalation, 2026-11-18 |
| 4 Build (Sprint 1) | devops-engineer (Sonnet) | 1 | 67,052 (subagent) | AIAD-248 audit exception (scripts/audit-gate.mjs) and minimatch override, local commit, 2026-11-18 |
| 4 Build (Sprint 1) | code-reviewer (Opus) | 1 | 44,837 (subagent) | PR #54 (AIAD-248) review, 2026-11-18 |
| 4 Build (Sprint 1) | frontend-engineer (Sonnet) | 2 | 190,086 (subagent) | AIAD-148 WidgetRenderer (PR #55) and review fixes, 2026-11-18 |
| 4 Build (Sprint 1) | code-reviewer (Opus) | 2 | 118,865 (subagent) | PR #55 (AIAD-148), two passes, 2026-11-18 |
| 4 Build (Sprint 1) | backend-engineer (Sonnet) | 2 | ≈110k (subagent; 73,924 + fix round estimate) | AIAD-245 log redaction gaps (PR #56) and review fixes, 2026-11-18 |
| 4 Build (Sprint 1) | code-reviewer (Opus) | 2 | ≈80k (subagent; 43,259 + re-review estimate) | PR #56 (AIAD-245), two passes, 2026-11-18 |
| 4 Build (Sprint 1) | orchestrator (Opus) | 1 | ≈150k (estimate) | Merges of #54, #50, #53; close steps on #51/#52; AIAD-148 and AIAD-245 started, 2026-11-18 |
| 4 Build (Sprint 1) | backend-engineer (Sonnet) | 1 | 134,718 (subagent) | AIAD-118 core CRM, issue and document tables (PR #59), 2026-11-19 |
| 4 Build (Sprint 1) | devops-engineer (Sonnet) | 1 | 76,744 (subagent) | AIAD-242 Compose e2e job (PR #61), local commit, 2026-11-19 |
| 4 Build (Sprint 1) | planner (Opus) | 1 | 130,936 (subagent) | Briefs AIAD-249 and AIAD-250 (PR #60), 2026-11-19 |
| 4 Build (Sprint 1) | code-reviewer (Opus) | 5 | 269,301 (subagent) | PR #59 (2 passes), PR #60 (2 passes), local AIAD-242 branch, 2026-11-19 |
| 4 Build (Sprint 1) | orchestrator (Opus) | 1 | ≈473k (measured, uncached input + output) | /sprint run of 2026-11-19 |
| 4 Build (Sprint 1) | main session | 1 | ≈157k (measured, uncached input + output) | Work of 2026-11-20 (no /sprint run); no sessions on 2026-11-21 and 2026-11-22 |
| 4 Build (Sprint 1) | devops-engineer (Sonnet) | 1 | 69,578 (subagent) | AIAD-250 CI minutes, local commit, 2026-11-23 |
| 4 Build (Sprint 1) | backend-engineer (Sonnet), frontend-engineer (Sonnet), planner (Opus) | 3 | 212,724 (subagent) | Review fixes: PR #64 (71,113), PR #55 (62,381), PR #60 (79,230), 2026-11-23 |
| 4 Build (Sprint 1) | code-reviewer (Opus) | 4 | 161,740 (subagent) | PR #64, AIAD-250 pre-push, PR #55 and PR #60 re-reviews, 2026-11-23 |
| 4 Build (Sprint 1) | orchestrator (Opus) | 1 | ≈182k (measured, uncached input + output) | First /sprint run of 2026-11-23 |
| 4 Build (Sprint 1) | backend-engineer (Sonnet) | 3 | 290,604 (subagent) | AIAD-119 (PR #71, 107,990), AIAD-123 (PR #72, 118,245), AIAD-254 Alembic heads fix (PR #73, 64,369), 2026-11-23 |
| 4 Build (Sprint 1) | code-reviewer (Opus) | 6 | 260,006 (subagent) | PRs #71, #72, #73, #62 (ADR-016) and re-reviews, 2026-11-23 |
| 4 Build (Sprint 1) | orchestrator (Opus) | 1 | ≈350k (estimate; ≈204k measured mid-run) | Second /sprint run of 2026-11-23: AIAD-254, ADR-016 on PR #62, this metrics PR; review fix rounds on #71 and #72 not yet counted |
| 4 Build (Sprint 1) | backend-engineer (Sonnet) | 3 | 340,516 (subagent) | First implementation of AIAD-124, PR #79 (110,632); AIAD-127, PR #80 (131,950); AIAD-125, PR #82 (97,934). Review fix rounds are not counted, 2026-11-24 |
| 4 Build (Sprint 1) | qa-engineer (Sonnet) | 1 | 141,296 (subagent) | AIAD-120 tenant isolation suite (PR #84), 2026-11-24 |
| 4 Build (Sprint 1) | devops-engineer (Sonnet) | 2 | 114,897 (subagent) | AIAD-243, PR #81 (65,969); AIAD-252 image check, no fixed image yet (48,928), 2026-11-24 |
| 4 Build (Sprint 1) | frontend-engineer (Sonnet) | 1 | 101,155 (subagent) | AIAD-126 (PR #83), first implementation, 2026-11-24 |
| 4 Build (Sprint 1) | code-reviewer (Opus) | 10 | 513,282 (subagent) | New calls after 2026-11-23 15:40: PR #74 (24,723), PR #72 merge re-review (26,588), PR #70 local merge re-review (34,736), PR #79 (109,977) and its re-review (70,257), PR #80 (54,484), PR #81 (37,237), PR #82 (39,826), PR #83 (57,785), local AIAD-120 branch (57,669). These are later passes than the 2026-11-23 rows. Resumed re-checks are not counted |
| 4 Build (Sprint 1) | orchestrator (Opus) | 1 | ≈1.97M (measured, uncached input + output) | /sprint runs from 2026-11-23 15:41 to 2026-11-24. The window starts where the ≈350k estimate of 2026-11-23 ends. Work: merges of #74 and #71, close steps of #62, #64, #72, #79, #80 to #84, the #70 e2e-stack gate and branch docs/metrics-sprint-1-2026-11-24 |
| 4 Build (Sprint 1) | all agents and main sessions | all | ≈35.26M (measured from session logs: input 13,076 + cache writes 30,863,303 + output 4,381,508) | Sprint 1 total from 2026-11-12 to 2026-11-26, counted from the Claude Code session logs on the Tech Lead's machine. Subagents ≈30.04M, main sessions ≈5.22M. Opus ≈23.92M, Sonnet ≈11.25M, Haiku ≈0.08M. Cache reads (≈582.8M) are not counted. CI review runs on GitHub are not counted. This row replaces the Sprint 1 rows above for the cap check |
| 4 Build (Sprint 1) | all agents and main sessions | all | ≈1.77M (measured from session logs, same basis) | 2026-11-26 after the first measurement to 2026-11-30: review rounds 1 to 4 on PR #110 (AIAD-132) and rounds 1 to 3 on PR #111 (AIAD-134), the Sprint 1 budget check and this metrics PR. Sprint 1 total: ≈37.03M |
| 4 Build (Sprint 1) | all agents and main sessions | all | ≈13.9M (Orchestrator running estimate, same basis; not re-measured from the logs) | 2026-11-30 to 2026-12-01: AIAD-133, 136, 137, 139, 138, 266, 263, 145, 147, 268, 267, 269, 270, 252 and the tracker PRs. **Sprint 1 total: ≈50.9M of the 80M cap (≈64%)** (sprint review, 2026-12-01) |
| 4 Build (Sprint 2) | all agents and main sessions | all | ≈0.8M (subagents 573k measured: backend-engineer 91k AIAD-273, 123k AIAD-151, 71k AIAD-151 review fixes, 97k AIAD-153, 99k AIAD-156; code-reviewer 33k PR #134, 59k PR #135; orchestrator ≈0.2M estimate) | 2026-12-01, first Sprint 2 /sprint run. **Sprint 2 total: ≈0.8M of the 60M cap (≈1%)**, pause at 48M |
| 4 Build (Sprint 2) | all agents and main sessions | all | ≈0.9M more (subagents ≈0.65M measured: AIAD-153, 156, 274, 272, 280 builds and fix rounds, reviews of #135 to #141; orchestrator ≈0.25M estimate) | 2026-12-01, same /sprint run after the first row: AIAD-156, 280 merged; 151 merged by the Tech Lead; 153 and 274 waiting for the Tech Lead; 272 closing. **Sprint 2 total: ≈1.7M of the 60M cap (≈3%)**, pause at 48M |
| 4 Build (Sprint 2) | all agents and main sessions | all | ≈1.0M more (subagents ≈0.70M measured: backend-engineer 79k AIAD-247, 98k AIAD-161, 61k #159 renumber, 56k + 58k #158 renumber and re-chain; planner 94k AIAD-291 and the registry decision; code-reviewer 42k #164, 30k #165, 29k #159; frontend-engineer 149k AIAD-179; orchestrator ≈0.3M estimate) | 2026-12-02 /sprint run after #156: AIAD-161 (#164) built, reviewed and closed; AIAD-247 (#165) and AIAD-179 (#166) built; #159 renumbered and merged by the Tech Lead; #158 registry decision (AIAD-291) and migration 0027. Sprint 2 running total ≈4.5M of 60M (7.5%). |
| 4 Build (Sprint 2) | all agents and main sessions | all | ≈84.01M (measured from session logs: uncached input + cache writes + output) | Sprint 2 total from 2026-12-01 00:00 UTC to the close of the sprint in the tracker (2026-12-09 09:40 UTC), counted from the Claude Code session logs on the Tech Lead's machine. Subagents ≈75.13M, main sessions ≈8.88M. Opus ≈43.61M, Sonnet ≈38.17M, Fable 5.2 ≈2.17M (main session of 2026-12-09), Haiku ≈0.05M. Cache reads (≈2,029M) are not counted. CI review runs on GitHub are not counted. The count includes ≈3.5M of Sprint 1 closing work before 12:13 UTC on 2026-12-01. This row replaces the three Sprint 2 rows above for the cap check. **Sprint 2 total: ≈84.0M of the 120M cap (≈70%)** (sprint review, 2026-12-09) |

**Total:** sum of the recorded token counts per phase. Phase 1 Discovery: ≈633k tokens (product-analyst ≈531k, orchestrator ≈102k). Phase 2 Architecture: ≈655k tokens (solution-architect ≈371k, devops-engineer 54,722, orchestrator ≈230k). Phase 3 Planning: at least ≈492k tokens (planner 296,682, orchestrator ≈195k), 25% of the 2M cap. This is a **lower bound**: the main-session work (Gate 2 record, PR #6 review rounds 2 and 3, Gate 3 approval) is not measured, so the real Phase 3 share is higher than 25% (PR #6 review, 2026-11-11, finding 7). Phase 4 Build: ≈1.75M tokens so far (Sprint 0 preparation, PR #7/#8 review fixes, AIAD-110 and AIAD-114, and on 2026-11-17 AIAD-116, AIAD-144 and AIAD-246 with ≈1.25M) of the 17M Sprint 1 cap, about 10%. On 2026-11-18 Sprint 1 added ≈1.41M (three runs), so Phase 4 is at ≈3.16M, about 19% of the cap. Main-session work on PRs #13 to #27 and on 2026-11-17 is not measured, and PRs #28 to #46 have no rows yet. From 2026-11-19 to 2026-11-23 Sprint 1 added ≈2.77M (the rows above), so Phase 4 is at ≈5.93M, about 35% of the 17M Sprint 1 cap, below the 80% pause. The session transcripts show a higher use for the same five days: ≈5.7M uncached input and output tokens, plus ≈90M cache reads. The subagent counts in this table are lower than that use. Thus the real share of the cap is higher than 35%. From 2026-11-23 15:40 to 2026-11-24 Sprint 1 added ≈3.18M (the six rows above), so Phase 4 is at ≈9.11M, about 54% of the 17M Sprint 1 cap, below the 80% pause. The subagent rows count only the first call of each agent. Resumed agents (review fix rounds and re-checks) are not in the rows. The session transcripts show ≈5.2M uncached input and output tokens for the same period. The rows record less than this use. Thus the real share of the cap is higher than 54%. Total so far: at least ≈10.89M tokens. USD is not measured. **Cap:** `budget.token_cap_usd` in `project/project.yaml` is a USD value. The team cannot measure USD in this setup, so it cannot compare spend with the cap in USD. The Orchestrator reports the token totals per phase and pauses at 80% of a phase cap in tokens (Gate 2 decision 14).

**Sprint 1 measurement, 2026-11-26:** the session logs give one measured Sprint 1 total. The counting basis is uncached input + cache writes + output. Cache reads are not counted. This is the basis of the earlier rows marked "measured, uncached input + output": for 2026-11-20 the logs give 157,012 tokens on this basis, the same as the row for that day. On this basis Sprint 1 used ≈35.26M tokens from 2026-11-12 to 2026-11-26. That is about 207% of the 17M Sprint 1 cap. Per day: 2.29M (11-12), 1.60M (11-16), 4.09M (11-17), 1.89M (11-18), 3.26M (11-19), 0.16M (11-20), 2.33M (11-23), 9.54M (11-24), 6.17M (11-25), 3.92M (11-26). Sprint 1 passed the 80% pause (13.6M) on 2026-11-23 and the cap on 2026-11-24. The sums in the paragraph above are too low, because the subagent rows count only part of the use. Without cache writes (uncached input + output only), Sprint 1 used ≈4.39M tokens, about 26% of the cap. The Tech Lead decides the basis for the cap and whether the cap changes. Method: sum the `usage` fields of each unique assistant response (message ID and request ID) in the JSONL files under `~/.claude/projects/<project>/`, subagent files included, with a timestamp on or after the first day of the sprint.

**Cap change, 2026-11-30:** the Tech Lead raised the cap for each build sprint from 17M to 60M tokens, with the pause at 48M (80%). The counting basis stays uncached input + cache writes + output. On 2026-11-30 Sprint 1 is at ≈37.03M, about 62% of the new cap. See the 2026-11-30 note in `project/decisions/gate-2.md`.

**Cap change for Sprint 1, 2026-11-30 (later):** the Tech Lead raised the Sprint 1 cap from 60M to 80M tokens, with the pause at 64M (80%), so that the remaining Sprint 1 tasks finish without a pause. Sprint 1 is at ≈42M (estimate). Sprints 2 and 3 keep 60M. See the second 2026-11-30 note in `project/decisions/gate-2.md`.

**Cap change for Sprint 2, 2026-12-07:** the Tech Lead raised the Sprint 2 cap from 60M to 80M tokens, with the pause at 64M (80%), so that Sprint 2 continues with #240, AIAD-309 and new tasks. Sprint 2 is at ≈45M (Orchestrator estimate). Sprint 3 keeps 60M. See the 2026-12-07 note in `project/decisions/gate-2.md`.

**Pause change for Sprint 2, 2026-12-07 (later):** the Tech Lead raised the Sprint 2 pause from 64M to 78M tokens. The cap stays at 80M. Sprint 2 is at ≈63M (Orchestrator estimate). The data-sources plan that the Tech Lead approved (PR #265) needs ≈76M at its sprint-2 cut line (rank 328). The Orchestrator pauses and asks the Tech Lead at 78M. The tasks after the cut line move to sprint 3 when the measured spend passes 76M, in the order given in `docs/plan.md` §14. Sprint 3 keeps 60M, with the pause at 48M. See the second 2026-12-07 note in `project/decisions/gate-2.md`.

**Cap change for Sprint 2, 2026-12-08:** the Tech Lead raised the Sprint 2 limits by 30M tokens. The cap is now 110M, the pause 108M and the cut line 106M. Sprint 2 is at ≈71M. No task moves out of sprint 2 at the old 76M cut line. Sprint 3 keeps 60M, with the pause at 48M. See the 2026-12-08 note in `project/decisions/gate-2.md`.

**Cap change for Sprint 2, 2026-12-08 (later):** the Tech Lead raised the Sprint 2 limits by 10M tokens more. The cap is now 120M, the pause 118M and the cut line 116M. Sprint 2 is at ≈77.3M, measured from the session logs from 2026-12-01 to 2026-12-08 at about 15:50 UTC (per day: 11.97M, 15.55M, 8.92M, 17.44M, 14.91M and 8.55M on 2026-12-01, 12-02, 12-03, 12-04, 12-07 and 12-08). The 14 open sprint-2 tasks have a planned use of about 15M. Sprint 3 keeps 60M, with the pause at 48M. See the second 2026-12-08 note in `project/decisions/gate-2.md`.

**Sprint 2 measurement, 2026-12-09:** the session logs give ≈84.01M tokens for Sprint 2 from 2026-12-01 00:00 UTC to 2026-12-09 09:40 UTC, on the same basis as before (uncached input + cache writes + output; method in the Sprint 1 measurement paragraph). Per day: 11.97M (12-01), 15.55M (12-02), 8.92M (12-03), 17.44M (12-04), 14.91M (12-07), 14.20M (12-08) and 1.02M (12-09 until 09:40 UTC). That is about 70% of the last Sprint 2 cap (120M) and about 140% of the first cap (60M). The count starts at midnight of 2026-12-01, so it includes ≈3.5M of Sprint 1 closing work that the Sprint 1 total (≈50.9M, an estimate) also holds. The sprint review of 2026-12-09 runs after the close and adds its own tokens on top; `docs/sprint-reviews/sprint-2.md` gives the count with the review. Sprint 3 keeps the 60M cap with the pause at 48M.

**Cap change for Sprint 3, 2026-12-09:** the Tech Lead raised the Sprint 3 cap by 30M tokens, from 60M to 90M. The pause is now 88M and the cut line 86M. Sprint 3 is at ≈7.1M, measured from the session logs from 2026-12-09 10:22 UTC to 15:40 UTC (12 tasks done), on the same basis as before. See the 2026-12-09 note in `project/decisions/gate-2.md`.
