import { test, expect, type Page } from '@playwright/test';
import { checkAxe, saveScreens } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['admin'] };
const pages = [
  { pageId: '00112233445566778899aabbccddeeff', addedAt: '2026-12-01T09:00:00Z' },
  { pageId: 'a1b2c3d4e5f60718293a4b5c6d7e8f90', addedAt: '2026-12-04T14:30:00Z' },
];

async function mockApi(page: Page, list: () => Promise<{ status: number; json?: unknown }>, roles = ['admin']) {
  const me = { userId: 'u1', name: 'Ada Lovelace', email: 'ada@example.test', roles, activeTenant: tenant, tenants: [tenant] };
  await page.route('**/api/me', (r) => r.fulfill({ json: me }));
  await page.route('**/api/freshness', (r) => r.fulfill({ json: [] }));
  await page.route('**/api/auth/csrf', (r) => r.fulfill({ json: { token: 'x' } }));
  await page.route('**/api/admin/teamos/excluded-pages', async (r) => r.fulfill(await list()));
}

const ok = async () => ({ status: 200, json: pages });
const empty = async () => ({ status: 200, json: [] });
const never = () => new Promise<never>(() => {});
const failing = async () => ({ status: 500, json: {} });

const STATES = [
  ['list', ok, 'Excluded pages'],
  ['empty', empty, 'No pages are excluded'],
  ['loading', never, 'Excluded pages'],
  ['error', failing, 'Could not load the excluded pages.'],
] as const;

for (const [state, list, text] of STATES) {
  test(`[REQ-057] excluded pages ${state} at both design widths`, async ({ page, browserName }) => {
    test.skip(browserName !== 'chromium', 'Chromium screenshots only');
    await mockApi(page, list);
    await page.goto('/admin/excluded-pages');
    await expect(page.getByText(text, { exact: true }).first()).toBeVisible();
    await saveScreens(page, `aiad-203-${state}`);
  });
}

test('[REQ-057] a page is added by keyboard, listed, and the screen has no serious axe violation', async ({ page, browserName }) => {
  const rows = [...pages];
  await mockApi(page, ok);
  await page.route('**/api/admin/teamos/excluded-pages', async (r) => {
    if (r.request().method() === 'POST') {
      rows.push({ pageId: 'ffeeddccbbaa99887766554433221100', addedAt: '2026-12-09T10:00:00Z' });
      return r.fulfill({ status: 201, json: { pageId: rows[2].pageId } });
    }
    return r.fulfill({ json: rows });
  });
  await page.goto('/admin/excluded-pages');
  await page.getByLabel('Page URL or ID').fill('https://www.notion.so/team/Page-ffeeddcc-bbaa-9988-7766-554433221100');
  await page.keyboard.press('Enter');
  await expect(page.getByText('ffeeddccbbaa99887766554433221100')).toBeVisible();
  await expect(page.getByText('Existing data goes at the next reconciliation.')).toBeVisible();
  if (browserName !== 'firefox') await checkAxe(page);
});

test('[REQ-057] a non-Admin sees the Admin-only message', async ({ page }) => {
  await mockApi(page, ok, ['management']);
  await page.goto('/admin/excluded-pages');
  await expect(page.getByText('Only Admins can open this page.')).toBeVisible();
});

test('[REQ-057] Remove opens a confirmation, Cancel by keyboard returns the focus, and the dialog has no serious axe violation', async ({ page, browserName }) => {
  await mockApi(page, ok);
  await page.goto('/admin/excluded-pages');
  const remove = page.getByRole('button', { name: `Remove page ${pages[0].pageId} from the list` });
  await remove.focus();
  await page.keyboard.press('Enter');
  const dialog = page.getByRole('dialog', { name: 'Remove this page from the list?' });
  await expect(dialog).toBeVisible();
  if (browserName === 'chromium') {
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.screenshot({ path: 'test-results/screens/aiad-203-dialog-1280x800.png' });
  }
  if (browserName !== 'firefox') await checkAxe(page);
  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
  await expect(remove).toBeFocused();
});
