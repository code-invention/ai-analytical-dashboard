# Endpoint security review pack (REQ-064, REQ-068, REQ-070, OQ-38)

This pack is for IT Operations. It lists each check, its result and where the evidence is.
The pack holds no host name beyond the three in `project/project.yaml`, no IP address, no key fingerprint and no secret.
A line marked **To fill by IT Operations** needs the real VM. No agent can run it.
High or critical findings block Gate 4 (REQ-064).

Status words: **Pass** (a test or a file proves it), **Open** (IT Operations must run it), **Finding** (a weakness; see the bug key).

## 1. Findings

| ID | Severity | Item | Bug |
|---|---|---|---|
| none | - | The automated checks found no state-changing route without CSRF protection and no token in SPA storage. The browser spec runs on a mocked API; a real login in the browser is Open (AIAD-450, section 6). | - |

IT Operations adds its own findings here. Keep exploit detail out of this public file; give the bug key only.

## 2. TLS

| Check | Result | Evidence |
|---|---|---|
| HTTPS only; HTTP redirects to HTTPS | Open | nginx-proxy with Let's Encrypt (ADR-002, ADR-011) |
| HSTS header sent by the app | Pass | `frontend/nginx.conf`, `frontend/e2e/skeleton.spec.ts` |
| Protocol and cipher grade | Open | Run the scanner below |

**To fill by IT Operations on the VM** (run from a host that may reach the URL; Dev and Staging are VPN-only):

```
testssl.sh --quiet --color 0 https://aiad.code-invention.com
```

Repeat for `https://aiad-dev.code-invention.com` and `https://aiad-staging.code-invention.com`. Expect TLS 1.2 or higher, a valid certificate and no weak cipher.

## 3. HTTP headers

| Header | Value (summary) | Result | Evidence |
|---|---|---|---|
| Content-Security-Policy | `default-src 'self'`, no inline script, `frame-ancestors 'none'` | Pass | `frontend/nginx.conf`, `skeleton.spec.ts` |
| Strict-Transport-Security | `max-age=31536000` | Pass | same |
| X-Content-Type-Options | `nosniff` | Pass | same |
| Referrer-Policy | `strict-origin-when-cross-origin` | Pass | same |
| Server version | hidden (`server_tokens off`) | Pass | same |

The `skeleton.spec.ts` test checks the headers on a page, an API response, a 404 and an asset.
**To fill by IT Operations:** confirm the same headers on the live URLs with `curl -sI <url>`.

## 4. Open ports

| Check | Result | Evidence |
|---|---|---|
| The Compose file publishes no port from `api`, `db`, `worker` or `web` | Pass | `deploy/compose.yaml` has no `ports:` key; only `deploy/compose.e2e.yaml` (CI only) publishes a local port |
| `db` and `migrate` sit on the `internal` network only; `api` is on `app`, `internal` and `egress`; `web` is on `proxy` and `app`; `worker` is on `internal` and `egress` (outbound connector calls) | Pass | `deploy/compose.yaml` networks (`internal` and `app` are internal networks; `egress` is not) |
| Only 80 and 443 are open to the internet | Open | Scan below |
| No database or admin UI is exposed | Open | Scan below |

**To fill by IT Operations** (from a host outside the office and the VPN):

```
nmap -Pn -p- <VM address>
```

Expect only 80 and 443 (plus SSH, see section 7). Then open the Dev and Staging URLs from outside the VPN. Expect a refused connection (REQ-068).

## 5. Routes without authentication

The app has these public paths: `/health`, `/api/auth/login`, `/api/auth/callback`. `GET /openapi.json` also needs no session (`openapi_url` is not disabled in `backend/src/aiad/main.py`). The nginx config does not proxy that path, so only the Compose network can reach it. A follow-up may disable `openapi_url` outside Dev. No webhook endpoint exists in the code today. If one ships, add it here with its signature check.

| Check | Result | Evidence |
|---|---|---|
| Every route outside the public list has a role guard | Pass | `backend/tests/auth/test_guards.py` |
| An API path without a session returns 401 | Pass | `frontend/e2e/skeleton.spec.ts`, `backend/tests/auth/test_session.py` |
| The public paths use safe methods only (GET) | Pass | `backend/tests/security/test_csrf_all_routes.py` |

## 6. CSRF and session (REQ-068, REQ-050)

| Check | Result | Evidence |
|---|---|---|
| Every state-changing route returns a CSRF 403 (not a role 403) for: no token, header only, no Origin, wrong Origin with a valid token pair, cookie only | Pass | `backend/tests/security/test_csrf_all_routes.py` reads the route table at run time; a new route is covered with no test change. The fake session has every role, and the test checks the 403 detail is a CSRF reason. Checked by disabling the CSRF check: the admin routes then fail. The exemption list is empty. |
| No state-changing route sits outside the guarded `/api/` prefix | Pass | same test |
| Valid token and Origin pass; a token of another session fails | Pass | `backend/tests/auth/test_csrf.py` |
| The session cookie is httpOnly, Secure and SameSite=Lax | Pass | `backend/tests/auth/test_login.py` |
| The CSRF cookie is httpOnly, Secure and SameSite=Strict | Pass | `backend/tests/auth/test_csrf.py` |
| The SPA sets no cookie and cannot read one through `document.cookie` | Pass, mocked API | `frontend/e2e/security.spec.ts` (the only cookie is the one the test seeds). |
| After a real login in the browser, the cookies and the callback URL carry no token | Open | The QA Engineer checks it when AIAD-450 adds a fake IdP to the e2e stack. Until then the backend tests above cover the real cookies. |
| No access or refresh token, and no CSRF token, in browser storage, IndexedDB (keys and values), Cache Storage (request URLs and response texts), cookies or the page HTML | Pass, mocked API | `frontend/e2e/security.spec.ts`. The CSRF token test signs out (a real write), checks the write carried the token, waits for the `/api/auth/csrf` request, dumps the contents of every store before the page can navigate, and fails if the synthetic token value or a JWT is found. |
| No access, refresh or ID token, and no JWT, in any response body or `Set-Cookie` header after a login, `/api/me`, `/api/auth/csrf` and a write; only the session and CSRF cookies are set (the login cookie is set and cleared), with their attributes | Pass | `backend/tests/security/test_no_token_in_responses.py` (fake OIDC provider of `test_login.py`, real MSAL flow) |
| The login callback sets only httpOnly, Secure, SameSite cookies and keeps no token | Pass | `backend/tests/auth/test_login.py` |

Known limit: only the e2e stack has no fake IdP (the backend tests have one), so the browser spec runs against a mocked API. It checks only what the SPA stores. The backend tests above cover the real cookie attributes and responses. A real login in the browser is Open: AIAD-450, planned by the Tech Lead.

Limit: the method-based route scan does not cover GET routes that change state. `GET /api/auth/callback` is one (OAuth by design).

## 7. SSH set-up (OQ-42, ADR-011)

Design: one deploy user, one `restrict,command=` key per environment, no password, no forwarding, no PTY, `AllowUsers`, fail2ban.

**To fill by IT Operations on the VM:**

```
sudo sshd -T | grep -E 'passwordauthentication|permitrootlogin|allowusers|allowtcpforwarding|x11forwarding'
sudo grep -c '^restrict,command=' /home/<deploy-user>/.ssh/authorized_keys
sudo fail2ban-client status sshd
```

Expected: password login off, root login off, only the deploy user allowed, forwarding off, one forced-command key per environment, fail2ban active. Do not paste key material or fingerprints into this file.

## 8. Secrets (REQ-070)

| Check | Result | Evidence |
|---|---|---|
| Secret scan on every PR into `development` or `main` and on every push to them | Pass | `secret-scan` job in `.github/workflows/ci.yml` (Gitleaks over the full history of the checkout), `.gitleaks.toml`. Other branches are scanned only when a PR opens from them. |
| No secret in logs or in AI prompts | Pass | `backend/tests/compliance/test_never_store.py`, `backend/tests/audit/test_audit_request_id.py` |
| Source credentials are stored encrypted | Pass | `backend/tests/admin/test_credentials.py` |
| App secrets live only in the VM `.env`, mode allows the deploy user only | Open | ADR-009; run `stat -c '%a %U' /opt/stacks/aiad-<env>/.env` |

## 9. OWASP Top 10 (2021)

| Item | Result | Evidence or note |
|---|---|---|
| A01 Broken access control | Pass | Role guard on every route (`test_guards.py`); tenant isolation by RLS (`backend/tests/isolation`, `backend/tests/tenancy`); CSRF test for every state-changing route, with the role guard out of the way (section 6) |
| A02 Cryptographic failures | Pass, with Open item | Credentials encrypted at rest; HSTS. TLS grade is Open (section 2) |
| A03 Injection | Pass | SQL through SQLAlchemy bound parameters; prompt injection tests in `backend/tests/agent/test_injection.py`; CSP blocks inline script |
| A04 Insecure design | Pass | ADR-003, ADR-004: server-side session, tenant context on each request |
| A05 Security misconfiguration | Open | Headers pass (section 3); ports and SSH are Open (sections 4, 7) |
| A06 Vulnerable components | Pass, with dated exceptions | `ci.yml`: `npm audit --audit-level=high` (frontend, scripts) fails on high or critical; `pip-audit` for the backend; the `sbom` job runs Grype with `severity-cutoff: critical` (fails on critical only) and the licence check. Image scan: the `scan` job in `deploy-dev.yml` and `promote-staging.yml` fails on critical only. Exceptions, each with an end date after which the check fails on its own: `orjson 3.13.0` (no fixed version) until 2027-01-29 (moved from 2027-01-15 on 2026-12-22), in `pip-audit` (PYSEC-2026-4403 to PYSEC-2026-4406, Tech Lead 2026-12-11, AIAD-480) and in the `sbom` job and the image scan (CVE-2026-120506, Tech Lead 2026-12-21, ADR-018); `perl-base` in the `api` image (CVE-2026-151128, CVE-2026-151129) until 2027-01-29 (moved from 2026-12-31 on 2026-12-22, ADR-017). |
| A07 Identification and authentication failures | Pass | Entra ID login with nonce and token checks (`test_login.py`); no local password |
| A08 Software and data integrity failures | Pass | Actions pinned by commit SHA; images pinned by digest where named in `ci.yml`; deploy only through the gated workflows (ADR-010) |
| A09 Logging and monitoring failures | Pass, with Open item | Structured logs with request ID (`backend/tests/test_logging.py`); the alert path on the VM is Open |
| A10 Server-side request forgery | Pass | Connector base URLs are fixed per source or checked by `validate_base_url` against the allowed source hosts (`backend/src/aiad/sync/http.py`, `backend/src/aiad/admin/connectors.py`). IT Operations: confirm the egress rule on the VM |

## 9a. Sign-off

IT Operations records name, date and the decision here: **To fill by IT Operations.**
