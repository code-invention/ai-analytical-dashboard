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
  // The card list shows HubSpot as connected once a connect call has passed.
  let connected = false;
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
    r.fulfill({
      json: ['moco', 'teamos', 'jira', 'hubspot'].map((source) =>
        source === 'hubspot' && connected ? { ...card(source), status: 'connected', hasCredentials: true } : card(source),
      ),
    }),
  );
  await page.route('**/api/admin/connectors/*/connect', async (r) => {
    const result = await connect();
    if ((result as { ok?: boolean }).ok) connected = true;
    await r.fulfill({ json: result });
  });
}

const never = () => new Promise<never>(() => {});
const fillMoco = async (page: Page, account: string) => {
  await page.getByLabel('Account name').fill(account);
  await page.getByLabel('API key', { exact: true }).fill('synthetic-key');
};

for (const [label, viewport, scale] of [
  ['1280', { width: 1280, height: 800 }, 1],
  // A 1280 px window at 200% zoom has a 640 x 400 CSS pixel viewport (ADR-015).
  ['200pct', { width: 640, height: 400 }, 2],
] as const) {
  const STATES = [
    ['step1', async () => ({}), async () => {}],
    // REQ-100: with an account name, "Open MOCO" is a link.
    ['step1-filled', async () => ({}), async (page: Page) => fillMoco(page, 'example')],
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
        await fillMoco(page, 'example');
        await page.getByRole('button', { name: 'Next' }).click();
      },
    ],
    [
      'failed',
      async () => fail,
      async (page: Page) => {
        await fillMoco(page, 'example');
        await page.getByRole('button', { name: 'Next' }).click();
        await expect(page.getByRole('button', { name: 'Test again' })).toBeVisible();
      },
    ],
    [
      'passed',
      async () => pass,
      async (page: Page) => {
        await fillMoco(page, 'example');
        await page.getByRole('button', { name: 'Next' }).click();
        await expect(page.getByText('The access works. AIAD stored it.')).toBeVisible();
      },
    ],
    [
      'confirm',
      async () => ({}),
      async (page: Page) => {
        await fillMoco(page, 'example');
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

test('[REQ-089] [REQ-076] the dialog works by keyboard and has no serious axe violation', async ({ page, browserName }) => {
  await mockApi(page, async () => pass);
  await page.goto('/admin/data-sources');
  const opener = page.getByRole('button', { name: 'Connect HubSpot' });
  await expect(opener).toBeVisible();
  // Tab from the page start to the opener: the buttons before it come first in the DOM order.
  for (let i = 0; i < 40 && !(await opener.evaluate((el) => el === document.activeElement)); i++) {
    await page.keyboard.press('Tab');
  }
  await expect(opener).toBeFocused();
  await page.keyboard.press('Enter');
  const token = page.getByLabel('Access token', { exact: true });
  await expect(token).toBeFocused();
  if (browserName !== 'firefox') await checkAxe(page);
  await page.keyboard.type('synthetic-token');

  // Escape asks first; "Keep editing" keeps the value.
  await page.keyboard.press('Escape');
  await expect(page.getByText('Close without saving?')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Keep editing' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByText('Close without saving?')).toBeHidden();
  await expect(token).toHaveValue('synthetic-token');
  await expect(token).toBeFocused();

  // Tab: token -> Show -> Cancel -> Next; Enter on Next runs the test.
  await page.keyboard.press('Tab');
  await page.keyboard.press('Tab');
  await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'Next' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('heading', { level: 2, name: 'Connect HubSpot: Test' })).toBeFocused();
  await expect(page.getByText('The access works. AIAD stored it.')).toBeVisible();
  if (browserName !== 'firefox') await checkAxe(page);

  // Close with the keyboard: the card is "Connected" and has no button, so the focus lands on its heading.
  // Tab from the step heading: the dialog close button, then the footer "Close".
  await page.keyboard.press('Tab');
  await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'Close' }).last()).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('dialog')).toBeHidden();
  const heading = page.getByRole('heading', { level: 2, name: 'HubSpot' });
  await expect(heading).toBeFocused();
  // The focus ring must show: the base :focus-visible rule gives a solid outline.
  await expect(heading).toHaveCSS('outline-style', 'solid');
  await expect(page.getByText('Connected', { exact: true })).toBeVisible();
});

test('[REQ-076] after a failed test, Back puts the focus on the step heading', async ({ page }) => {
  await mockApi(page, async () => fail);
  await page.goto('/admin/data-sources');
  await page.getByRole('button', { name: 'Connect MOCO' }).click();
  await fillMoco(page, 'example');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('button', { name: 'Back' })).toBeVisible();
  // The step heading has the focus; Tab: dialog close button, then "Back".
  await page.keyboard.press('Tab');
  await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'Back' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('heading', { level: 2, name: 'Connect MOCO: Access' })).toBeFocused();
});

test('[REQ-076] Escape then "Close and discard" gives the focus back to the Connect button of the card', async ({
  page,
}) => {
  await mockApi(page, async () => pass);
  await page.goto('/admin/data-sources');
  await page.getByRole('button', { name: 'Connect MOCO' }).click();
  await fillMoco(page, 'example');
  await page.keyboard.press('Escape');
  await expect(page.getByRole('button', { name: 'Keep editing' })).toBeFocused();
  await page.keyboard.press('Shift+Tab');
  await expect(page.getByRole('button', { name: 'Close and discard' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('dialog')).toBeHidden();
  await expect(page.getByRole('button', { name: 'Connect MOCO' })).toBeFocused();
});
