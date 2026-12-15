# AIAD-481: External: IT Operations reviews the operations runbook and restores a backup with it alone (before Gate 4)

**Story:** AIAD-77 · **Requirement IDs:** REQ-074, REQ-065 · **Labels:** devops, external · **Estimate:** S · **Sprint:** 3
**Risk:** risk:high — No code. The restore handles a backup with personal data and the offline `age` private key.
**Depends on:** AIAD-222
**Owner:** IT Operations (external item, not agent work; it stays in `backlog` until the owner confirms, then moves to `done`)
**Due:** before Gate 4 (Tech Lead 2026-12-15)
**ADRs:** ADR-009 (`project/decisions/adr-009-app-secrets-on-the-vm.md`), ADR-011 (`project/decisions/adr-011-environments-and-deploy-flow.md`)

## Goal
IT Operations confirms that the operations runbook is correct and complete: a person who has only `docs/runbook/` can restore a backup.

## Context
- The two checks were "Done when" items of AIAD-222. Only IT Operations can do them, so the Tech Lead moved them to this item on 2026-12-15.
- Runbook: `docs/runbook/README.md` (start here), `docs/runbook/backup-restore.md`.
- Preconditions for the restore: a stack folder with `compose.yaml` and `.env`, a backup in the EU target and the `age` private key. No Production stack exists on 2026-12-15.
- `deploy/restore.sh` is a restore test. No script and no tested procedure restores a backup into a live Production stack. IT Operations says in the review if it needs one before Gate 4.

## Done when
- [ ] IT Operations reviewed every page of `docs/runbook/` (REQ-065).
- [ ] IT Operations completed a restore with the runbook and no other source, and recorded the duration against the RTO of 1 business day (REQ-074).
- [ ] Each finding is a fix task in the tracker.
- [ ] Confirmation: a comment of IT Operations on this item.
