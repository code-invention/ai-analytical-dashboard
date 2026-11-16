---
status: accepted   # proposed | accepted | superseded
date: 2026-11-10
---
# ADR-009: App secrets in `/opt/stacks/aiad-<env>/.env` on the VM (exception to "secrets only in GitHub/Azure")

## Context
`CLAUDE.md` and `docs/ai-usage-policy.md` section 3 say that secrets live only in GitHub or Azure environment secrets. PRD section 7 puts the app secrets of each environment in `/opt/stacks/aiad-<env>/.env`, which IT Operations manages. Admins enter source credentials in the app (REQ-002). Requirements served: REQ-002, REQ-070, REQ-084. Open question: OQ-02.

## Decision
- **App secrets** (database passwords, Entra client secret, session secret, OpenAI key, SMTP password, credential encryption key) live only in `/opt/stacks/aiad-<env>/.env`. IT Operations fills them from `deploy/.env.example` (names only). File owner: the environment's deploy user; mode `600`. Each environment has its own values.
- **Source credentials** that Admins enter (MOCO, Jira, Notion, HubSpot) are stored encrypted (AES-256-GCM, `cryptography` AESGCM, random nonce per value) in `app.connector_credential`, tenant-scoped with RLS. The key `CREDENTIALS_ENCRYPTION_KEY` lives in `.env`. (Amended 2026-11-16, AIAD-112: the key is 32 random bytes in standard base64 with padding, 44 characters, one value per environment; IT Operations backs it up with the `.env` backup, because a lost key makes the stored credentials unreadable.) The API never returns a secret value.
- **Deploy secrets** stay in GitHub as repository secrets (GitHub Free has no environment secrets for private repositories): `AIAD_DEPLOY_KEY_DEV`, `AIAD_DEPLOY_KEY_STAGING`, `AIAD_DEPLOY_KEY_PROD`, `AIAD_HOST`, `AIAD_KNOWN_HOSTS` (later `AIAD_PROD_HOST`, `AIAD_PROD_KNOWN_HOSTS`). The PRD names `AIAD_DEPLOY_KEY`; one key per environment needs the suffix.
- No secret is in the Compose file, the images, the repository, logs or prompts. Logging redacts known secret names. CI runs a secret scan on every PR.
- Rotation: at handover, after any suspected leak, and when a person with access leaves.

## Alternatives considered
| Option | Pros | Cons |
| --- | --- | --- |
| **`.env` on the VM, owned by IT Ops (chosen, PRD)** | Secrets never leave the server; no secret store to run; IT Ops controls them | Exception to `CLAUDE.md`; plain text on disk (protected by file mode and disk access) |
| GitHub repository secrets pushed at deploy time | Matches `CLAUDE.md` | On GitHub Free every workflow can read every repository secret; secrets would travel to the VM on each deploy |
| Azure Key Vault or HashiCorp Vault | Audit and rotation features | New service and identity setup; no Azure hosting in this project |

## Consequences
- The Tech Lead records the exception; `docs/ai-usage-policy.md` section 3 needs an update.
- Backups of `.env` are IT Ops' job (VM-level backup).
- The database dump contains encrypted source credentials only; the key is not in the dump.
