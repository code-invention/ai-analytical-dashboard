import { test, expect, type Page } from '@playwright/test';
import { checkAxe } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['admin'] };
const idle = { state: 'none', runAfter: null, endedAt: null, counts: {} };
const connectors = [
  {
    source: 'moco',
    enabled: true,
    hasCredentials: true,
    filters: {},
    paused: false,
    status: 'connected',
    lastSuccessAt: '2026-12-08T13:05:00Z',
    lastRun: null,
    counts: { user: 56 },
    firstImport: idle,
  },
];

async function mockApi(page: Page, initial: string) {
  let state = initial;
  const me = {
    userId: 'u1',
    name: 'Ada Lovelace',
    email: 'ada@example.test',
    roles: ['admin'],
    activeTenant: tenant,
    tenants: [tenant],
  };
  await page.route('**/api/me', (r) => r.fulfill({ json: me }));
  await page.route('**/api/freshness', (r) => r.fulfill({ json: [] }));
  await page.route('**/api/auth/csrf', (r) => r.fulfill({ json: { token: 'x' } }));
  await page.route('**/api/admin/connectors', (r) => r.fulfill({ json: connectors }));
  await page.route('**/api/admin/prebuilt-dashboards', (r) => r.fulfill({ json: { state } }));
  await page.route('**/api/admin/prebuilt-dashboards/retry', (r) => {
    state = 'pending';
    return r.fulfill({ status: 202, json: { state } });
  });
}

const STATES = [
  // The mock connector has a finished import: the state none offers "Create now".
  ['none', 'The standard dashboard is not on the Dashboards page.'],
  // A dashboard that is ready when the page opens shows no notice (Tech Lead 2026-12-16, page review).
  ['created', null],
  ['failed', 'AIAD could not create the standard dashboard.'],
] as const;

for (const [label, viewport, scale] of [
  ['1280', { width: 1280, height: 800 }, 1],
  // A 1280 px window at 200% zoom has a 640 x 400 CSS pixel viewport (ADR-015).
  ['200pct', { width: 640, height: 400 }, 2],
] as const) {
  for (const [state, text] of STATES) {
    test(`[REQ-094] [REQ-076] standard dashboards ${state} at ${label}`, async ({ browser, browserName }) => {
      test.skip(browserName !== 'chromium', 'Chromium screenshots only');
      const context = await browser.newContext({
        viewport,
        deviceScaleFactor: scale,
      });
      const page = await context.newPage();
      await mockApi(page, state);
      await page.goto('/admin/data-sources');
      await expect(page.getByRole('heading', { level: 2 }).first()).toBeVisible();
      // The screen reader copy in the live region comes first; the visible Alert is last.
      if (text) await expect(page.getByText(text, { exact: true }).last()).toBeVisible();
      else await expect(page.getByText(/standard dashboard/)).toHaveCount(0);
      await page.screenshot({
        path: `test-results/screens/aiad-378-${state}-${label}.png`,
      });
      await context.close();
    });
  }
}

test('[REQ-094] [REQ-076] "Try again" works by keyboard, and the page has no serious axe violation', async ({
  page,
  browserName,
}) => {
  await mockApi(page, 'failed');
  await page.goto('/admin/data-sources');
  if (browserName !== 'firefox') await checkAxe(page);
  const retry = page.getByRole('button', { name: 'Try again' });
  for (let i = 0; i < 30 && !(await retry.evaluate((el) => el === document.activeElement)); i++) await page.keyboard.press('Tab');
  await expect(retry).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByText('AIAD creates the standard dashboard after the first import.').last()).toBeVisible();
  if (browserName !== 'firefox') await checkAxe(page);
});
