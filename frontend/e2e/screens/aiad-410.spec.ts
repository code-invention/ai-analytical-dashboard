import { test, expect, type Page } from '@playwright/test';

// Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['admin'] };
const idle = { state: 'none', runAfter: null, endedAt: null, counts: {} };
const connector = (source: string, counts: object) => ({
  source,
  enabled: true,
  hasCredentials: true,
  filters: {},
  paused: false,
  status: 'connected',
  lastSuccessAt: '2026-12-08T13:05:00Z',
  lastRun: null,
  counts,
  firstImport: idle,
});
const overview = [
  connector('moco', { time_entry: 1, user: 56, absence: 2, project: 1 }),
  connector('teamos', { company: 1, deal: 3, deal_company: 2, client: 1 }),
  connector('jira', { issue: 1, issue_status_change: 12, sprint: 2 }),
  connector('hubspot', { contact: 2, owner: 1, employment: 1, planned_billing: 2 }),
];

async function mockApi(page: Page, roles: string[]) {
  const me = { userId: 'u1', name: 'Ada Lovelace', email: 'ada@example.test', roles, activeTenant: tenant, tenants: [tenant] };
  await page.route('**/api/me', (r) => r.fulfill({ json: me }));
  await page.route('**/api/freshness', (r) => r.fulfill({ json: [] }));
  await page.route('**/api/auth/csrf', (r) => r.fulfill({ json: { token: 'x' } }));
  await page.route('**/api/admin/connectors', (r) => r.fulfill({ json: overview }));
  await page.route('**/api/admin/prebuilt-dashboards', (r) => r.fulfill({ json: { state: 'none' } }));
}

for (const [label, viewport, scale] of [
  ['1280', { width: 1280, height: 800 }, 1],
  // A 1280 px window at 200% zoom has a 640 x 400 CSS pixel viewport (ADR-015).
  ['200pct', { width: 640, height: 400 }, 2],
] as const) {
  for (const [state, roles, text] of [
    ['cards', ['admin'], 'MOCO'],
    ['non-admin', ['viewer'], 'Only Admins and Management users can open this page.'],
  ] as const) {
    test(`[REQ-087] [REQ-088] data sources ${state} at ${label}`, async ({ browser, browserName }) => {
      test.skip(browserName !== 'chromium', 'Chromium screenshots only');
      const context = await browser.newContext({ viewport, deviceScaleFactor: scale });
      const page = await context.newPage();
      await mockApi(page, [...roles]);
      await page.goto('/admin/data-sources');
      await expect(page.getByText(text, { exact: true }).first()).toBeVisible();
      await page.screenshot({ path: `test-results/screens/aiad-410-${state}-${label}.png` });
      await context.close();
    });
  }
}
