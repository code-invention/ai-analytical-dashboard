import { test, expect } from '@playwright/test';

// Runs against the real stack (web + api + db). vite preview has no backend and no nginx headers.
test.skip(!process.env.E2E_BASE_URL, 'set E2E_BASE_URL to the web service of a running stack');

const sameHeaders = (headers: Record<string, string>) => {
  expect(headers['content-security-policy']).toContain("frame-ancestors 'none'");
  expect(headers['content-security-policy']).toContain("script-src 'self'");
  expect(headers['content-security-policy']).not.toContain('unsafe-inline');
  expect(headers['strict-transport-security']).toMatch(/max-age=\d+/);
  expect(headers['x-content-type-options']).toBe('nosniff');
  expect(headers['referrer-policy']).toBe('strict-origin-when-cross-origin');
  expect(headers['server']).not.toMatch(/\d/);
};

test('[REQ-062] the page shows "db ok" through web, api and db, with no CSP violation', async ({ page }) => {
  const problems: string[] = [];
  page.on('console', (m) => m.type() === 'error' && problems.push(m.text()));
  // The stack has no Entra login; a signed-in user is mocked so the page shell renders.
  const tenant = { id: 't1', name: 'Tenant One', roles: ['management'] };
  await page.route('**/api/me', (route) =>
    route.fulfill({ json: { userId: 'u1', activeTenant: tenant, roles: ['management'], tenants: [tenant] } }),
  );
  // The header freshness indicator (AIAD-156) calls an API that needs the session; without a session it gets 401.
  await page.route('**/api/freshness', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/dashboards', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/chat/sessions', (route) => route.fulfill({ json: [] }));
  await page.goto('/');
  await expect(page.getByText('db ok')).toBeVisible();
  expect(problems).toEqual([]);
});

test('[REQ-062] GET /health through web returns 200 and a body without data', async ({ request }) => {
  const response = await request.get('/health');
  expect(response.status()).toBe(200);
  expect(await response.json()).toEqual({ status: 'ok' });
});

test('[REQ-050] GET /api/ping is gone and an API path without a session returns 401', async ({ request }) => {
  expect((await request.get('/api/ping')).status()).toBe(401);
  expect((await request.get('/api/widgets/validate')).status()).toBe(401);
});

test('[REQ-068] security headers are on the page, an API response, a 404 and an asset', async ({ request }) => {
  for (const path of ['/', '/api/auth/login', '/health', '/api/does-not-exist', '/assets/missing.js']) {
    sameHeaders((await request.get(path)).headers());
  }
});

test('[REQ-068] an unknown SPA route falls back to index.html', async ({ request }) => {
  const response = await request.get('/some/client/route');
  expect(response.status()).toBe(200);
  expect(response.headers()['content-type']).toContain('text/html');
  sameHeaders(response.headers());
});

const HEX32 = /^[0-9a-f]{32}$/;

test('[REQ-070] web replaces a client X-Request-ID on an API location', async ({ request }) => {
  const response = await request.get('/api/widgets/validate', { headers: { 'X-Request-ID': 'client-chosen-id' } });
  const id = response.headers()['x-request-id'];
  expect(id).not.toBe('client-chosen-id');
  expect(id).toMatch(HEX32);
});

test('[REQ-070] web replaces a valid client X-Request-ID on /health', async ({ request }) => {
  const client = '0123456789abcdef0123456789abcdef';
  const id = (await request.get('/health', { headers: { 'X-Request-ID': client } })).headers()['x-request-id'];
  expect(id).toMatch(HEX32);
  expect(id).not.toBe(client);
});

test('[REQ-070] /health without a client X-Request-ID returns a 32-hex ID', async ({ request }) => {
  expect((await request.get('/health')).headers()['x-request-id']).toMatch(HEX32);
});

// Keep this test last: it empties the shared probe bucket, so later tests would get a 429.
test('[REQ-068] a rate-limited response (429) keeps the security headers', async ({ request }) => {
  const responses = await Promise.all(Array.from({ length: 40 }, () => request.get('/health')));
  const limited = responses.filter((r) => r.status() === 429);
  expect(limited.length).toBeGreaterThan(0);
  for (const r of limited) sameHeaders(r.headers());
});
