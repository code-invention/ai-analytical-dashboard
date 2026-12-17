import { test, expect, type Page } from '@playwright/test';
import { checkAxe } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['admin'] };
const none = { state: 'none', runAfter: null, endedAt: null, counts: {} };
const running = { state: 'running', runAfter: null, endedAt: null, counts: {} };
const card = (source: string, firstImport = none) => ({
  source,
  enabled: true,
  hasCredentials: true,
  filters: {},
  paused: false,
  status: 'connected',
  lastSuccessAt: null,
  lastRun: null,
  counts: {},
  firstImport,
});
const databases = (n: number) => ({
  databases: Array.from({ length: n }, (_, i) => ({
    id: `id-${i}`,
    title: `Database ${i + 1}`,
    parentTitle: i % 2 ? 'Team space' : null,
  })),
  truncated: false,
});
const projects = [
  { key: 'AAA', name: 'Alpha', selected: true, selectable: true },
  { key: 'BBB', name: 'Beta', selected: true, selectable: true },
  { key: 'TAL', name: 'Talent', selected: false, selectable: false },
];
const inside = { insideBusinessHours: true, startsAt: '2026-12-08T18:00:00+01:00' };
const outside = { insideBusinessHours: false, startsAt: '2026-12-08T20:00:00+01:00' };

interface Mock {
  databases?: unknown;
  window?: unknown;
  link?: { status: number; json: unknown };
  projects?: unknown;
}

async function mockApi(page: Page, mock: Mock = {}) {
  // A started import turns the card to "running", as the API does.
  let started = false;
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
  await page.route('**/api/admin/registry/clients/review**', (r) => r.fulfill({ json: { records: [] } }));
  await page.route('**/api/admin/connectors', (r) =>
    r.fulfill({
      json: ['moco', 'teamos', 'jira', 'hubspot'].map((source) => card(source, started ? running : none)),
    }),
  );
  await page.route('**/api/admin/connectors/teamos/databases', (r) => r.fulfill({ json: mock.databases ?? databases(12) }));
  await page.route('**/api/admin/connectors/jira/projects', (r) => r.fulfill({ json: mock.projects ?? projects }));
  await page.route('**/api/admin/connectors/teamos/resolve-link', (r) =>
    r.fulfill({ status: mock.link?.status ?? 200, json: mock.link?.json ?? { id: 'id-link', title: 'Client projects' } }),
  );
  await page.route('**/api/admin/connectors/first-import-window', (r) => r.fulfill({ json: mock.window ?? inside }));
  await page.route(/\/api\/admin\/connectors\/(teamos|jira)$/, (r) =>
    r.fulfill({ json: { reconcileQueued: true } }),
  );
  await page.route('**/api/admin/connectors/*/sync', async (r) => {
    started = true;
    await r.fulfill({ status: 202, json: { queued: true } });
  });
}

const passed = { ok: true, failureClass: null, entity: null, message: 'ok', readable: ['companies'] };

const resume = async (page: Page, name: string) => {
  await page.goto('/admin/data-sources');
  await page.getByRole('button', { name: `Continue setup of ${name}` }).click();
  await expect(page.getByRole('dialog')).toBeVisible();
};

for (const [label, viewport, scale] of [
  ['1280', { width: 1280, height: 800 }, 1],
  // A 1280 px window at 200% zoom has a 640 x 400 CSS pixel viewport (ADR-015).
  ['200pct', { width: 640, height: 400 }, 2],
] as const) {
  const STATES: [string, string, Mock, (page: Page) => Promise<void>][] = [
    ['card', 'Notion', {}, async () => {}],
    ['teamos-list', 'Notion', {}, async (p) => void (await expect(p.getByRole('checkbox').first()).toBeVisible())],
    [
      'teamos-search',
      'Notion',
      {},
      async (p) => {
        await p.getByRole('searchbox').fill('database 12');
        await expect(p.getByRole('checkbox')).toHaveCount(1);
      },
    ],
    [
      'teamos-empty',
      'Notion',
      { databases: { databases: [], truncated: false } },
      async (p) => void (await expect(p.getByText('AIAD cannot see a database.')).toBeVisible()),
    ],
    [
      'teamos-link-error',
      'Notion',
      {
        link: {
          status: 422,
          json: { failureClass: 'not_a_database', message: 'This link opens a page, not a database. Open the projects database in Notion and copy its link.' },
        },
      },
      async (p) => {
        await p.getByLabel('Or paste a Notion link').fill('https://example.test/page');
        await p.getByRole('button', { name: 'Next' }).click();
        await expect(p.getByText(/opens a page, not a database/)).toBeVisible();
      },
    ],
    [
      'teamos-link-confirm',
      'Notion',
      {},
      async (p) => {
        await p.getByLabel('Or paste a Notion link').fill('https://example.test/database');
        await p.getByRole('button', { name: 'Next' }).click();
        await expect(p.getByRole('button', { name: 'Use this database' })).toBeVisible();
      },
    ],
    ['jira-list', 'Jira', {}, async (p) => void (await expect(p.getByRole('checkbox', { name: 'Talent' })).toBeDisabled())],
    [
      'jira-removal',
      'Jira',
      {},
      async (p) => {
        await p.getByRole('checkbox', { name: 'Alpha' }).uncheck();
        await p.getByRole('button', { name: 'Next' }).click();
        await expect(p.getByText(/AIAD removes the stored data of Alpha/)).toBeVisible();
      },
    ],
    // A source with a selection (or none to make) opens at step 4.
    ['import-inside', 'MOCO', {}, async (p) => void (await expect(p.getByText(/starts today at 18:00/)).toBeVisible())],
    [
      'import-outside',
      'MOCO',
      { window: outside },
      async (p) => void (await expect(p.getByText('The first import starts now.')).toBeVisible()),
    ],
    [
      'import-confirm',
      'MOCO',
      {},
      async (p) => {
        await p.getByRole('button', { name: 'Start now' }).click();
        await expect(p.getByRole('button', { name: 'Start import now' })).toBeVisible();
      },
    ],
  ];
  for (const [state, source, mock, act] of STATES) {
    test(`[REQ-091] [REQ-092] connect dialog ${state} at ${label}`, async ({ browser, browserName }) => {
      test.skip(browserName !== 'chromium', 'Chromium screenshots only');
      const context = await browser.newContext({ viewport, deviceScaleFactor: scale });
      const page = await context.newPage();
      await mockApi(page, mock);
      await page.goto('/admin/data-sources');
      if (state !== 'card') {
        await page.getByRole('button', { name: `Continue setup of ${source}` }).click();
        await expect(page.getByRole('dialog')).toBeVisible();
      }
      await act(page);
      // A button that turns from disabled to enabled fades its colour: wait for the end of it.
      await page.waitForTimeout(500);
      await page.screenshot({ path: `test-results/screens/aiad-374-${state}-${label}.png` });
      await context.close();
    });
  }
}

test('[REQ-091] [REQ-092] [REQ-076] Notion by keyboard: search, list choice, Next, "Start now" with its confirmation, "Finish", focus on the card heading', async ({
  page,
  browserName,
}) => {
  await mockApi(page);
  await page.goto('/admin/data-sources');
  const opener = page.getByRole('button', { name: 'Continue setup of Notion' });
  for (let i = 0; i < 40 && !(await opener.evaluate((el) => el === document.activeElement)); i++) {
    await page.keyboard.press('Tab');
  }
  await expect(opener).toBeFocused();
  await page.keyboard.press('Enter');
  const step3 = page.getByRole('heading', { level: 2, name: 'Connect Notion: Choose what to sync' });
  await expect(step3).toBeFocused();
  if (browserName !== 'firefox') await checkAxe(page);

  // Tab: dialog close button, then the search field.
  await page.keyboard.press('Tab');
  await page.keyboard.press('Tab');
  await expect(page.getByRole('searchbox')).toBeFocused();
  await page.keyboard.type('database 1');
  await expect(page.getByRole('status').filter({ hasText: 'of 12 databases' })).toBeVisible();
  await expect(page.getByRole('checkbox')).toHaveCount(4);
  await page.keyboard.press('Tab');
  await expect(page.getByRole('checkbox').first()).toBeFocused();
  await page.keyboard.press('Space');
  await expect(page.getByRole('checkbox').first()).toBeChecked();
  await page.keyboard.press('Tab');
  await expect(page.getByRole('checkbox').nth(1)).toBeFocused();
  await page.keyboard.press('Space');
  // A second choice does not replace the first one.
  await expect(page.getByRole('checkbox').nth(1)).toBeChecked();
  await expect(page.getByRole('checkbox').first()).toBeChecked();
  // The two other checkboxes, link field, "Close", "Next".
  await page.keyboard.press('Tab');
  await page.keyboard.press('Tab');
  await page.keyboard.press('Tab');
  await expect(page.getByLabel('Or paste a Notion link')).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'Close' }).last()).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'Next' })).toBeFocused();
  await page.keyboard.press('Enter');
  const step4 = page.getByRole('heading', { level: 2, name: 'Connect Notion: First import' });
  await expect(step4).toBeFocused();
  await expect(page.getByText('The first import starts today at 18:00 (Europe/Berlin), after business hours.')).toBeVisible();
  // "Finish" turns from disabled to enabled with a colour transition: wait for the end of it before axe reads the colours.
  await expect(page.getByRole('button', { name: 'Finish' })).toBeEnabled();
  await page.waitForTimeout(400);
  if (browserName !== 'firefox') await checkAxe(page);

  // Tab: dialog close button, "Start now", "Finish".
  await page.keyboard.press('Tab');
  await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'Start now' })).toBeFocused();
  await page.keyboard.press('Space');
  await expect(page.getByRole('button', { name: 'Cancel' })).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'Start import now' })).toBeFocused();
  // Escape dismisses the confirmation; the focus goes to the step heading.
  await page.keyboard.press('Escape');
  await expect(page.getByText(/uses part of the request limit/)).toBeHidden();
  await expect(step4).toBeFocused();
  await page.keyboard.press('Tab');
  await page.keyboard.press('Tab');
  await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'Finish' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('dialog')).toBeHidden();
  // "Continue setup" is gone: the focus is on the card heading.
  await expect(page.getByRole('heading', { level: 2, name: 'Notion' })).toBeFocused();
  await expect(page.getByText('First import running').first()).toBeVisible();
});

test('[REQ-091] [REQ-076] a pasted link by keyboard: the confirmation shows the title, "Change link" returns the focus to the search field', async ({
  page,
}) => {
  await mockApi(page);
  await resume(page, 'Notion');
  await expect(page.getByRole('checkbox').first()).toBeVisible();
  // Heading, close button, search field, the checkboxes, link field. Firefox adds the scrolling list as a stop: press Tab until the field.
  const link = page.getByLabel('Or paste a Notion link');
  for (let i = 0; i < 30 && !(await link.evaluate((el) => el === document.activeElement)); i++) await page.keyboard.press('Tab');
  await expect(page.getByLabel('Or paste a Notion link')).toBeFocused();
  await page.keyboard.type('https://example.test/database');
  await page.keyboard.press('Tab');
  await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'Next' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByText('Use the database "Client projects"?')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Use this database' })).toBeFocused();
  await page.keyboard.press('Shift+Tab');
  await expect(page.getByRole('button', { name: 'Change link' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('searchbox')).toBeFocused();
  await expect(page.getByLabel('Or paste a Notion link')).toHaveValue('https://example.test/database');
});

test('[REQ-091] [REQ-076] the removal warning by keyboard: Space deselects, Next warns, "Keep editing" returns the focus to the first field', async ({
  page,
}) => {
  await mockApi(page);
  await resume(page, 'Jira');
  await expect(page.getByRole('checkbox', { name: 'Alpha' })).toBeVisible();
  // Heading, close button, first project.
  await page.keyboard.press('Tab');
  await page.keyboard.press('Tab');
  await expect(page.getByRole('checkbox', { name: 'Alpha' })).toBeFocused();
  await page.keyboard.press('Space');
  await expect(page.getByRole('checkbox', { name: 'Alpha' })).not.toBeChecked();
  // "Beta", then "Close" (the disabled TAL checkbox is skipped), then "Next".
  await page.keyboard.press('Tab');
  await page.keyboard.press('Tab');
  await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'Next' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByText('AIAD removes the stored data of Alpha at the next reconciliation.')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Keep editing' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('checkbox', { name: 'Alpha' })).toBeFocused();
});

test('[REQ-089] [REQ-076] Escape closes the dialog at step 3 and gives the focus back to "Continue setup"', async ({ page }) => {
  await mockApi(page);
  await resume(page, 'Jira');
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog')).toBeHidden();
  await expect(page.getByRole('button', { name: 'Continue setup of Jira' })).toBeFocused();
});

test('[REQ-092] [REQ-076] outside business hours step 4 has no "Start now"', async ({ page }) => {
  await mockApi(page, { window: outside });
  await resume(page, 'MOCO');
  await expect(page.getByRole('heading', { level: 2, name: 'Connect MOCO: First import' })).toBeFocused();
  await expect(page.getByText('The first import starts now.')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Start now' })).toHaveCount(0);
});

for (const [label, viewport, scale] of [
  ['1280', { width: 1280, height: 800 }, 1],
  ['200pct', { width: 640, height: 400 }, 2],
] as const) {
  test(`[REQ-091] [REQ-086] connect dialog nothing-to-choose at ${label}`, async ({ browser, browserName }) => {
    test.skip(browserName !== 'chromium', 'Chromium screenshots only');
    const context = await browser.newContext({ viewport, deviceScaleFactor: scale });
    const page = await context.newPage();
    await mockApi(page);
    // The card list shows HubSpot as not connected: the dialog starts at step 1 and moves to step 3 after the pass.
    await page.route('**/api/admin/connectors', (r) =>
      r.fulfill({ json: [{ ...card('hubspot'), status: 'not_connected', hasCredentials: false }] }),
    );
    await page.route('**/api/admin/connectors/hubspot/connect', (r) => r.fulfill({ json: passed }));
    await page.goto('/admin/data-sources');
    await page.getByRole('button', { name: 'Connect HubSpot' }).click();
    await page.getByLabel('Access token', { exact: true }).fill('abc');
    await page.keyboard.press('Enter');
    await expect(page.getByText('The access works. AIAD stored it.')).toBeVisible();
    await page.getByRole('button', { name: 'Next' }).click();
    await expect(page.getByRole('heading', { level: 2, name: 'Connect HubSpot: Choose what to sync' })).toBeFocused();
    await expect(page.getByText('AIAD imports from HubSpot')).toBeVisible();
    await expect(page.getByText('There is nothing to choose.')).toBeVisible();
    await page.waitForTimeout(500);
    await page.screenshot({ path: `test-results/screens/aiad-374-nothing-to-choose-${label}.png` });
    await context.close();
  });
}
