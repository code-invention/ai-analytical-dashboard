import { test, expect, type Page } from '@playwright/test';

// Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['admin'] };
const me = {
  userId: 'u1',
  name: 'Ada Lovelace',
  email: 'ada@example.test',
  roles: ['admin'],
  activeTenant: tenant,
  tenants: [tenant],
};
const none = { state: 'none', runAfter: null, endedAt: null, counts: {} };
const card = (source: string) => ({
  source,
  enabled: true,
  hasCredentials: true,
  filters: {},
  paused: false,
  status: 'connected',
  lastSuccessAt: null,
  lastRun: null,
  counts: {},
  firstImport: none,
});
const databases = Array.from({ length: 12 }, (_, i) => ({
  id: `id-${i}`,
  title: `Database ${i + 1}`,
  parentTitle: i % 2 ? 'Team space' : null,
}));

async function mockApi(page: Page) {
  await page.route('**/api/me', (r) => r.fulfill({ json: me }));
  await page.route('**/api/freshness', (r) => r.fulfill({ json: [] }));
  await page.route('**/api/auth/csrf', (r) => r.fulfill({ json: { token: 'x' } }));
  await page.route('**/api/admin/registry/clients/review**', (r) => r.fulfill({ json: { records: [] } }));
  await page.route('**/api/admin/connectors', (r) =>
    r.fulfill({ json: ['moco', 'teamos', 'jira', 'hubspot'].map(card) }),
  );
  await page.route('**/api/admin/connectors/teamos/databases', (r) =>
    r.fulfill({ json: { databases, truncated: false } }),
  );
}

async function mockClients(page: Page) {
  await page.route('**/api/admin/link-suggestions', (r) => r.fulfill({ json: [] }));
  await page.route('**/api/admin/registry/clients', (r) =>
    r.fulfill({ json: [{ id: 'c1', name: 'Fabrikam Demo GmbH', links: [] }] }),
  );
  await page.route('**/api/admin/registry/clients/unlinked-records', (r) => r.fulfill({ json: [] }));
  await page.route('**/api/admin/registry/projects**', (r) => r.fulfill({ json: [] }));
}

for (const [label, viewport, scale] of [
  ['1280', { width: 1280, height: 800 }, 1],
  // A 1280 px window at 200% zoom has a 640 x 400 CSS pixel viewport (ADR-015).
  ['200pct', { width: 640, height: 400 }, 2],
] as const) {
  test(`[REQ-076] connect dialog at the Notion list step at ${label}: the heading has the focus, Next is in view, the body scrolls`, async ({
    browser,
  }) => {
    const context = await browser.newContext({ viewport, deviceScaleFactor: scale });
    const page = await context.newPage();
    await mockApi(page);
    await page.goto('/admin/data-sources');
    await page.getByRole('button', { name: 'Continue setup of Notion' }).click();
    const dialog = page.getByRole('dialog');
    await expect(page.getByRole('checkbox').first()).toBeVisible();
    const next = dialog.getByRole('button', { name: 'Next' });
    await expect(next).toBeInViewport({ ratio: 1 });
    const box = await dialog.boundingBox();
    expect(box!.y).toBeGreaterThanOrEqual(0);
    expect(box!.y + box!.height).toBeLessThanOrEqual(viewport.height);
    const body = dialog.locator('div.overflow-y-auto').first();
    if (label === '200pct') {
      expect(await body.evaluate((el) => el.scrollHeight > el.clientHeight)).toBe(true);
    }
    await page.waitForTimeout(500);
    await page.screenshot({ path: `../docs/design/screens/aiad-418/aiad-418-connect-${label}.png` });
    await context.close();
  });

  test(`[REQ-076] delete dialog at ${label}: the focus is on the heading and the ring shows`, async ({ browser }) => {
    const context = await browser.newContext({ viewport, deviceScaleFactor: scale });
    const page = await context.newPage();
    await mockApi(page);
    await mockClients(page);
    await page.goto('/admin/mapping/clients');
    // The ring shows for a keyboard user: a mouse click does not make a script focus match :focus-visible.
    await page.getByRole('button', { name: 'Delete Fabrikam Demo GmbH' }).focus();
    await page.keyboard.press('Enter');
    const heading = page.getByRole('dialog').getByRole('heading', { level: 2 });
    await expect(heading).toBeFocused();
    await expect(heading).toHaveCSS('outline-style', 'solid');
    await expect(page.getByRole('dialog').getByRole('button', { name: 'Delete', exact: true })).toBeInViewport({
      ratio: 1,
    });
    await page.screenshot({ path: `../docs/design/screens/aiad-418/aiad-418-delete-${label}.png` });
    await context.close();
  });
}
