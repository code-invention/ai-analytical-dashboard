import { test, expect, type Page } from '@playwright/test';
import { checkAxe } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['admin'] };
const idle = { state: 'none', runAfter: null, endedAt: null, counts: {} };
const card = (source: string, over: object) => ({
  source,
  enabled: true,
  hasCredentials: true,
  filters: {},
  paused: false,
  status: 'connected',
  lastSuccessAt: null,
  lastRun: null,
  counts: {},
  firstImport: idle,
  ...over,
});
const overview = [
  card('moco', { lastSuccessAt: '2026-12-08T13:05:00Z', counts: { time_entry: 1234, user: 56, absence: 78 } }),
  card('teamos', { status: 'not_connected', hasCredentials: false }),
  card('jira', {
    status: 'sync_failed',
    lastSuccessAt: '2026-12-01T09:00:00Z',
    lastRun: { status: 'failed', message: 'Jira rejected the access. Replace the access.' },
    counts: { issue: 310 },
  }),
  card('hubspot', { paused: true, firstImport: { ...idle, state: 'scheduled', runAfter: '2026-12-09T01:30:00Z' } }),
];

async function mockApi(page: Page, roles: string[], connectors: () => Promise<{ status: number; json?: unknown }>) {
  const me = { userId: 'u1', name: 'Ada Lovelace', email: 'ada@example.test', roles, activeTenant: tenant, tenants: [tenant] };
  await page.route('**/api/me', (r) => r.fulfill({ json: me }));
  await page.route('**/api/freshness', (r) => r.fulfill({ json: [] }));
  await page.route('**/api/auth/csrf', (r) => r.fulfill({ json: { token: 'x' } }));
  await page.route('**/api/admin/connectors', async (r) => r.fulfill(await connectors()));
  await page.route('**/api/admin/prebuilt-dashboards', (r) => r.fulfill({ json: { state: 'none' } }));
}

const ok = async () => ({ status: 200, json: overview });
const never = () => new Promise<never>(() => {});
const failing = async () => ({ status: 500, json: {} });

const STATES = [
  ['cards', ['admin'], ok, 'MOCO'],
  ['loading', ['admin'], never, 'Data sources'],
  ['error', ['admin'], failing, 'Could not load the data sources.'],
  ['non-admin', ['viewer'], ok, 'Only Admins and Management users can open this page.'],
] as const;

for (const [label, viewport, scale] of [
  ['1280', { width: 1280, height: 800 }, 1],
  // A 1280 px window at 200% zoom has a 640 x 400 CSS pixel viewport (ADR-015).
  ['200pct', { width: 640, height: 400 }, 2],
] as const) {
  for (const [state, roles, connectors, text] of STATES) {
    test(`[REQ-088] [REQ-076] data sources ${state} at ${label}`, async ({ browser, browserName }) => {
      test.skip(browserName !== 'chromium', 'Chromium screenshots only');
      const context = await browser.newContext({ viewport, deviceScaleFactor: scale });
      const page = await context.newPage();
      await mockApi(page, [...roles], connectors);
      await page.goto('/admin/data-sources');
      await expect(page.getByText(text, { exact: true }).first()).toBeVisible();
      await page.screenshot({ path: `test-results/screens/aiad-202-${state}-${label}.png` });
      await context.close();
    });
  }
}

test('[REQ-088] [REQ-076] the cards page has no serious axe violation, and "Try again" works by keyboard', async ({ page, browserName }) => {
  let fail = true;
  await mockApi(page, ['admin'], async () => (fail ? failing() : ok()));
  await page.goto('/admin/data-sources');
  const retry = page.getByRole('button', { name: 'Try again' });
  await retry.focus();
  fail = false;
  await page.keyboard.press('Enter');
  await expect(page.getByRole('heading', { level: 2, name: 'Jira' })).toBeVisible();
  await expect(page.getByText('Sync failed')).toBeVisible();
  if (browserName !== 'firefox') await checkAxe(page);
});
