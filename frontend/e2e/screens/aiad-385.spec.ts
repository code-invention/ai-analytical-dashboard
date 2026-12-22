import { test, expect, type Page } from '@playwright/test';
import { checkAxe } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['admin'] };
const me = { userId: 'u1', name: 'Ada Lovelace', email: 'ada@example.test', roles: ['admin'], activeTenant: tenant, tenants: [tenant] };
const card = (source: string, oauthAvailable = false, stored = false) => ({
  source,
  enabled: false,
  hasCredentials: false,
  accessKind: stored ? 'oauth' : null,
  oauthAvailable,
  filters: {},
  paused: false,
  status: stored ? 'connected' : 'not_connected',
  lastSuccessAt: null,
  lastRun: null,
  counts: {},
  firstImport: { state: 'none', runAfter: null, endedAt: null, counts: {} },
});

async function mock(page: Page, oauthAvailable: boolean, stored = false) {
  await page.route('**/api/me', (r) => r.fulfill({ json: me }));
  await page.route('**/api/freshness', (r) => r.fulfill({ json: [] }));
  await page.route('**/api/auth/csrf', (r) => r.fulfill({ json: { token: 'x' } }));
  await page.route('**/api/admin/connectors/teamos/test', (r) =>
    r.fulfill({ json: { ok: true, failureClass: null, entity: null, message: 'ok', readable: ['projects'] } }),
  );
  await page.route('**/api/admin/prebuilt-dashboards', (r) => r.fulfill({ json: { state: 'none' } }));
  await page.route('**/api/admin/connectors', (r) =>
    r.fulfill({ json: [card('moco'), card('teamos', oauthAvailable, stored), card('jira'), card('hubspot')] }),
  );
}

const sizes = [
  ['1280', { width: 1280, height: 800 }],
  // A 1280 px window at 200% zoom has a 640 x 400 CSS pixel viewport (ADR-015).
  ['200pct', { width: 640, height: 400 }],
] as const;

const shot = async (page: Page, name: string, label: string) => {
  if (process.env.UPDATE_SCREENS === '1') await page.getByRole('dialog').screenshot({ path: `../docs/design/screens/aiad-385/${name}-${label}.png` });
};

for (const [label, viewport] of sizes) {
  test.describe(`${label}`, () => {
    test.use({ viewport, deviceScaleFactor: label === '200pct' ? 2 : 1 });

    test(`[REQ-096] [REQ-076] Connect with Notion first, then the API key path, by keyboard at ${label}`, async ({ page, browserName }) => {
      await mock(page, true);
      await page.goto('/admin/data-sources');
      await page.getByRole('button', { name: 'Connect Notion' }).click();
      const dialog = page.getByRole('dialog');
      const link = dialog.getByRole('link', { name: 'Connect with Notion' });
      await expect(link).toHaveAttribute('href', '/api/admin/connectors/teamos/oauth/start');
      await expect(dialog.getByRole('textbox', { name: 'Integration secret' })).toHaveCount(0);
      await expect(dialog.getByRole('button', { name: 'Next' })).toHaveCount(0);
      await expect(dialog).not.toContainText('keyShown');
      if (browserName === 'chromium') await checkAxe(page);
      await shot(page, 'step1-notion', label);
      const useKey = dialog.getByRole('button', { name: 'Use an API key instead' });
      await useKey.focus();
      await page.keyboard.press('Enter');
      await expect(dialog.getByRole('textbox', { name: 'Integration secret' })).toBeFocused();
      if (browserName === 'chromium') await checkAxe(page);
      await shot(page, 'step1-key', label);
    });

    test(`[REQ-096] [REQ-076] Notion sign-in off shows a disabled button with its reason at ${label}`, async ({ page, browserName }) => {
      await mock(page, false);
      await page.goto('/admin/data-sources');
      await page.getByRole('button', { name: 'Connect Notion' }).click();
      const dialog = page.getByRole('dialog');
      await expect(dialog.getByRole('button', { name: 'Connect with Notion' })).toBeDisabled();
      await expect(dialog.getByText(/Notion sign-in is not set up/)).toBeVisible();
      await expect(dialog.getByRole('textbox', { name: 'Integration secret' })).toBeVisible();
      if (browserName === 'chromium') await checkAxe(page);
      await shot(page, 'step1-off', label);
    });

    test(`[REQ-096] [REQ-076] the stopped return says that AIAD saved nothing and leaves the URL clean at ${label}`, async ({ page, browserName }) => {
      await mock(page, true);
      await page.goto('/admin/data-sources?connect=teamos&step=1&oauth=stopped');
      const dialog = page.getByRole('dialog');
      await expect(dialog.getByText('You stopped the Notion connection.')).toBeVisible();
      await expect(dialog.getByText(/AIAD saved nothing/)).toBeVisible();
      await expect(dialog.getByRole('alert').filter({ hasText: 'You stopped the Notion connection.' })).toBeFocused();
      await expect.poll(() => new URL(page.url()).search).toBe('');
      if (browserName === 'chromium') await checkAxe(page);
      await shot(page, 'stopped', label);
    });

    test(`[REQ-096] the return with step=2 runs the access test at ${label}`, async ({ page, browserName }) => {
      await mock(page, true, true);
      await page.goto('/admin/data-sources?connect=teamos&step=2');
      const dialog = page.getByRole('dialog');
      await expect(dialog.getByText('The access works. AIAD stored it.')).toBeVisible();
      await expect.poll(() => new URL(page.url()).search).toBe('');
      if (browserName === 'chromium') await checkAxe(page);
      await shot(page, 'step2', label);
    });
  });
}
