import { test, expect, type Page } from '@playwright/test';
import { checkAxe } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['admin'] };
const idle = { state: 'none', runAfter: null, endedAt: null, counts: {} };
const card = (source: string) => ({
  source,
  enabled: true,
  hasCredentials: false,
  filters: {},
  paused: false,
  status: 'not_connected',
  lastSuccessAt: null,
  lastRun: null,
  counts: {},
  firstImport: idle,
});
const fail = {
  ok: false,
  failureClass: 'permission_missing',
  entity: 'absences',
  message: 'The key cannot read absences. Use a key with read access to absences.',
  readable: [],
};
const pass = {
  ok: true,
  failureClass: null,
  entity: null,
  message: 'ok',
  readable: ['people', 'absences', 'time entries'],
};

async function mockApi(page: Page, connect: () => Promise<unknown>) {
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
  await page.route('**/api/admin/connectors', (r) =>
    r.fulfill({ json: ['moco', 'teamos', 'jira', 'hubspot'].map(card) }),
  );
  await page.route('**/api/admin/connectors/*/connect', async (r) => r.fulfill({ json: await connect() }));
}

const never = () => new Promise<never>(() => {});
const fillMoco = async (page: Page, address: string) => {
  await page.getByLabel('MOCO address').fill(address);
  await page.getByLabel('API key', { exact: true }).fill('synthetic-key');
};

for (const [label, viewport, scale] of [
  ['1280', { width: 1280, height: 800 }, 1],
  // A 1280 px window at 200% zoom has a 640 x 400 CSS pixel viewport (ADR-015).
  ['200pct', { width: 640, height: 400 }, 2],
] as const) {
  const STATES = [
    ['step1', async () => ({}), async () => {}],
    [
      'step1-error',
      async () => ({}),
      async (page: Page) => {
        await fillMoco(page, 'example.com');
        await page.getByRole('button', { name: 'Next' }).click();
      },
    ],
    [
      'testing',
      never,
      async (page: Page) => {
        await fillMoco(page, 'example.mocoapp.com');
        await page.getByRole('button', { name: 'Next' }).click();
      },
    ],
    [
      'failed',
      async () => fail,
      async (page: Page) => {
        await fillMoco(page, 'example.mocoapp.com');
        await page.getByRole('button', { name: 'Next' }).click();
        await expect(page.getByRole('button', { name: 'Test again' })).toBeVisible();
      },
    ],
    [
      'passed',
      async () => pass,
      async (page: Page) => {
        await fillMoco(page, 'example.mocoapp.com');
        await page.getByRole('button', { name: 'Next' }).click();
        await expect(page.getByText('The access works. AIAD stored it.')).toBeVisible();
      },
    ],
    [
      'confirm',
      async () => ({}),
      async (page: Page) => {
        await fillMoco(page, 'example.mocoapp.com');
        await page.keyboard.press('Escape');
        await expect(page.getByText('Close without saving?')).toBeVisible();
      },
    ],
  ] as const;
  for (const [state, connect, act] of STATES) {
    test(`[REQ-089] [REQ-090] connect dialog ${state} at ${label}`, async ({ browser, browserName }) => {
      test.skip(browserName !== 'chromium', 'Chromium screenshots only');
      const context = await browser.newContext({
        viewport,
        deviceScaleFactor: scale,
      });
      const page = await context.newPage();
      await mockApi(page, connect);
      await page.goto('/admin/data-sources');
      await page.getByRole('button', { name: 'Connect MOCO' }).click();
      await expect(page.getByRole('dialog')).toBeVisible();
      await act(page);
      await page.screenshot({
        path: `test-results/screens/aiad-373-${state}-${label}.png`,
      });
      await context.close();
    });
  }
}

test('[REQ-089] [REQ-076] the dialog works by keyboard and has no serious axe violation', async ({
  page,
  browserName,
}) => {
  await mockApi(page, async () => pass);
  await page.goto('/admin/data-sources');
  const opener = page.getByRole('button', { name: 'Connect HubSpot' });
  await opener.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByLabel('Access token', { exact: true })).toBeFocused();
  if (browserName !== 'firefox') await checkAxe(page);
  await page.keyboard.type('synthetic-token');
  await page.getByRole('button', { name: 'Next' }).focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('heading', { level: 2, name: 'Connect HubSpot: Test' })).toBeFocused();
  await expect(page.getByText('The access works. AIAD stored it.')).toBeVisible();
  if (browserName !== 'firefox') await checkAxe(page);
  await page.getByRole('button', { name: 'Close' }).last().focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('dialog')).toBeHidden();
  await expect(opener).toBeFocused();
});
