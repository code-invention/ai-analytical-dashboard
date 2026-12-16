import { test, expect, type Page } from '@playwright/test';
import { checkAxe, saveScreens } from '../support/screens';

// The pages to leave out of TeamOS (REQ-057). Since 2026-12-16 the list is a dialog that the TeamOS card of the
// Data sources page opens; it has no page of its own (Tech Lead, page review).
// Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['admin'] };
const me = { userId: 'u1', name: 'Ada Lovelace', email: 'ada@example.test', roles: ['admin'], activeTenant: tenant, tenants: [tenant] };
const pages = [
  { pageId: '00112233445566778899aabbccddeeff', addedAt: '2026-12-01T09:00:00Z' },
  { pageId: 'a1b2c3d4e5f60718293a4b5c6d7e8f90', addedAt: '2026-12-04T14:30:00Z' },
];
const none = { state: 'none', runAfter: null, endedAt: null, counts: {} };
// TeamOS has no access yet: the list must be ready before the first import.
const card = (source: string) => ({
  source,
  enabled: source !== 'teamos',
  hasCredentials: source !== 'teamos',
  filters: {},
  paused: false,
  status: source === 'teamos' ? 'not_connected' : 'connected',
  lastSuccessAt: null,
  lastRun: null,
  counts: {},
  firstImport: none,
});

async function mockApi(page: Page, list: () => Promise<{ status: number; json?: unknown }>) {
  await page.route('**/api/me', (r) => r.fulfill({ json: me }));
  await page.route('**/api/freshness', (r) => r.fulfill({ json: [] }));
  await page.route('**/api/auth/csrf', (r) => r.fulfill({ json: { token: 'x' } }));
  await page.route('**/api/admin/prebuilt-dashboards', (r) => r.fulfill({ json: { state: 'none' } }));
  await page.route('**/api/admin/registry/clients/review**', (r) => r.fulfill({ json: { records: [] } }));
  await page.route('**/api/admin/connectors', (r) => r.fulfill({ json: ['moco', 'teamos', 'jira', 'hubspot'].map(card) }));
  await page.route('**/api/admin/teamos/excluded-pages', async (r) => r.fulfill(await list()));
}

async function openList(page: Page) {
  await page.goto('/admin/data-sources');
  await page.getByRole('button', { name: /^Pages to leave out/ }).click();
  const dialog = page.getByRole('dialog', { name: 'Pages to leave out of TeamOS' });
  await expect(dialog).toBeVisible();
  return dialog;
}

const ok = async () => ({ status: 200, json: pages });
const empty = async () => ({ status: 200, json: [] });
const never = () => new Promise<never>(() => {});
const failing = async () => ({ status: 500, json: {} });

const STATES = [
  ['list', ok, 'Page 2'],
  ['empty', empty, 'No page is left out.'],
  ['loading', never, 'Loading the list…'],
  ['error', failing, 'AIAD could not load the list. Try again in a moment.'],
] as const;

for (const [state, list, text] of STATES) {
  test(`[REQ-057] pages to leave out ${state} at both design widths`, async ({ page, browserName }) => {
    test.skip(browserName !== 'chromium', 'Chromium screenshots only');
    await mockApi(page, list);
    const dialog = await openList(page);
    await expect(dialog.getByText(text, { exact: true })).toBeVisible();
    await saveScreens(page, `aiad-203-${state}`);
  });
}

test('[REQ-057] [REQ-076] the menu has no item for the list, and the TeamOS card shows the count', async ({ page, browserName }) => {
  await mockApi(page, ok);
  await page.goto('/admin/data-sources');
  await expect(page.getByRole('button', { name: 'Pages to leave out (2)' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Excluded pages' })).toHaveCount(0);
  if (browserName === 'chromium') await saveScreens(page, 'aiad-203-card');
});

test('[REQ-057] [REQ-077] a page is added by keyboard and listed by its number; no page ID shows; the dialog has no serious axe violation', async ({
  page,
  browserName,
}) => {
  const rows = [...pages];
  await mockApi(page, ok);
  await page.route('**/api/admin/teamos/excluded-pages', async (r) => {
    if (r.request().method() === 'POST') {
      rows.push({ pageId: 'ffeeddccbbaa99887766554433221100', addedAt: '2026-12-09T10:00:00Z' });
      return r.fulfill({ status: 201, json: { pageId: rows[2].pageId } });
    }
    return r.fulfill({ json: rows });
  });
  const dialog = await openList(page);
  await dialog.getByLabel('Notion page link').fill('https://www.notion.so/team/Page-ffeeddcc-bbaa-9988-7766-554433221100');
  await page.keyboard.press('Enter');
  await expect(dialog.getByRole('rowheader', { name: 'Page 3' })).toBeVisible();
  // The one live region announces the result; the visible copy is hidden from the accessibility tree.
  await expect(dialog.getByRole('status')).toHaveText(/^Page added\./);
  await expect(dialog.getByText('ffeeddccbbaa99887766554433221100')).toHaveCount(0);
  await expect(dialog.getByRole('link', { name: 'Open in Notion: page 3 (new tab)' })).toHaveAttribute(
    'href',
    'https://www.notion.so/ffeeddccbbaa99887766554433221100',
  );
  if (browserName !== 'firefox') await checkAxe(page);
  // Escape closes the dialog; the focus returns to the card, which counts the new page.
  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
  await expect(page.getByRole('button', { name: 'Pages to leave out (3)' })).toBeFocused();
});

test('[REQ-057] [REQ-076] Remove asks first; Escape returns to the list and the focus to the row button; the confirmation has no serious axe violation', async ({
  page,
  browserName,
}) => {
  await mockApi(page, ok);
  const dialog = await openList(page);
  const remove = dialog.getByRole('button', { name: 'Remove page 1 from the list' });
  await remove.focus();
  await page.keyboard.press('Enter');
  await expect(dialog.getByText('Remove this page from the list?')).toBeVisible();
  await expect(dialog.getByRole('button', { name: 'Keep on the list' })).toBeFocused();
  await expect(dialog.getByRole('button', { name: 'Remove from the list' })).toHaveClass(/bg-error/);
  // The confirmation links to the page that comes back.
  await expect(dialog.getByRole('link', { name: 'Open in Notion: page 1 (new tab)' })).toHaveAttribute(
    'href',
    `https://www.notion.so/${pages[0].pageId}`,
  );
  if (browserName === 'chromium') {
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.screenshot({ path: 'test-results/screens/aiad-203-confirm-1280x800.png' });
  }
  if (browserName !== 'firefox') await checkAxe(page);
  await page.keyboard.press('Escape');
  await expect(dialog).toBeVisible();
  await expect(remove).toBeFocused();
});

// A 1280 px window at 200% zoom has a 640 x 400 CSS pixel viewport (ADR-015).
test('[REQ-076] at 200% zoom the dialog fits the window, Close is in view and the list does not scroll sideways', async ({ browser }) => {
  const viewport = { width: 640, height: 400 };
  const context = await browser.newContext({ viewport, deviceScaleFactor: 2 });
  const page = await context.newPage();
  await mockApi(page, ok);
  const dialog = await openList(page);
  await expect(dialog.getByRole('rowheader', { name: 'Page 2' })).toBeVisible();
  await expect(dialog.getByRole('heading', { level: 2 })).toBeFocused();
  await expect(dialog.getByRole('button', { name: 'Close' }).last()).toBeInViewport({ ratio: 1 });
  const box = await dialog.boundingBox();
  expect(box!.y).toBeGreaterThanOrEqual(0);
  expect(box!.y + box!.height).toBeLessThanOrEqual(viewport.height);
  const body = dialog.locator('div.overflow-y-auto').first();
  expect(await body.evaluate((el) => el.scrollWidth <= el.clientWidth)).toBe(true);
  await page.screenshot({ path: 'test-results/screens/aiad-203-list-200pct.png' });
  await context.close();
});
