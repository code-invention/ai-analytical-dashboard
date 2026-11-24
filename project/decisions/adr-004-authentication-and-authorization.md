---
status: accepted   # proposed | accepted | superseded
date: 2026-11-10
---
# ADR-004: Entra ID login through a FastAPI backend-for-frontend, roles from Entra groups per tenant

## Context
PRD sections 4.10 and 5 require Microsoft Entra ID login handled by FastAPI as a backend-for-frontend (BFF), tokens only on the server, an httpOnly session cookie, and roles from the Entra groups "AIAD Management" and "AIAD Admin" per tenant. A user can belong to more than one tenant (the Tech Lead is Admin in two). EW-Tec and futurebrains may have their own directories (OQ-11). Requirements served: REQ-050, REQ-051, REQ-052, REQ-053, REQ-054, REQ-068, REQ-085. Open questions: OQ-11, OQ-23, OQ-37.

## Decision
- One single-tenant app registration in the Code Invention Entra directory, with one redirect URI per environment (Dev, Staging, Production). EW-Tec and futurebrains users join as B2B guests. IT Operations creates the groups "AIAD Management – <tenant>" and "AIAD Admin – <tenant>" in that directory (OQ-11).
- Authorization code flow with PKCE through MSAL for Python (confidential client). The API validates the ID token, reads the `groups` claim (token configured to emit only groups assigned to the app, which avoids the group overage), and discards all Entra tokens. AIAD does not call Microsoft Graph in v1.
- The table `app.tenant_group_map` maps group object IDs to (tenant, role). IT Operations or the Tech Lead set it with a CLI command on the server; the Admin UI cannot change it, so an Admin cannot raise their own access.
- Server-side session in `app.web_session`. Cookie `__Host-aiad_session`: httpOnly, Secure, SameSite=Lax, opaque random ID (only its hash is stored). Lifetime 8 hours absolute, 60 minutes idle (OQ-37). Roles are evaluated at each login (REQ-052).
- One active tenant per session. A user in several tenants picks one; the header shows it; a switch rotates the session ID (OQ-23).
- The login checks `returnTo` on the server: only a same-origin relative path is accepted; otherwise the redirect goes to `/`.
- CSRF: double-submit token in the `X-CSRF-Token` header for every state-changing request, plus an `Origin` check.
- Authorization in two layers: FastAPI dependencies check the role per route (Admin routes, Management routes); row-level security enforces tenant and role in the database (ADR-003).

## Alternatives considered
| Option | Pros | Cons |
| --- | --- | --- |
| **BFF with server session (chosen, PRD)** | No token in the browser; simple revocation; works with nginx static hosting | Session state in the database; CSRF handling needed |
| SPA with MSAL.js and bearer tokens | Stateless API; common pattern | Tokens in browser storage (violates REQ-050/REQ-068); XSS can steal them |
| Multi-tenant app registration across three directories | No guest accounts | Needs admin consent in each directory and issuer validation per tenant; more IT work; not needed if guests work |

## Consequences
- Only these routes have no session: `GET /api/auth/login`, `GET /api/auth/callback`, `GET /health` and the webhooks `POST /api/webhooks/{source}/{tenantKey}` (signature check instead). `POST /api/auth/logout` and `GET /api/auth/csrf` require a session.
- Every environment (Dev, Staging, Production) uses the same login (REQ-050).
- Tests use synthetic users with a test-only login stub; the stub is not part of the production image build target.

## Amendments
- **DRAFT, not in force. Needs the Tech Lead's signature (merge of this PR, or an edit that removes the word DRAFT).** 2026-11-24: IT Operations names the groups `AIAD-<Tenant>-<Role>`, for example `AIAD-CodeInvention-Management` and `AIAD-CodeInvention-Admin`. This replaces "AIAD Management – <tenant>" and "AIAD Admin – <tenant>" in the Decision section. Only groups assigned to the app registration reach the ID token (AIAD-257).
