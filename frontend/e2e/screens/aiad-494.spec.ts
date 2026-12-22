import { test, expect, type Page } from '@playwright/test';
import { checkAxe } from '../support/screens';

// The sign-in of a source that is not Notion (AIAD-494). The Notion states are in aiad-385.spec.ts.
// Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['admin'] };
const me = { userId: 'u1', name: 'Ada Lovelace', email: 'ada@example.test', roles: ['admin'], activeTenant: tenant, tenants: [tenant] };
const card = (source: string, oauthAvailable: boolean, signedIn = false) => ({
  source,
  enabled: signedIn,
  hasCredentials: signedIn,
  accessKind: signedIn ? 'oauth' : null,
  oauthAvailable,
  filters: {},
  paused: false,
  status: signedIn ? 'connected' : 'not_connected',
  lastSuccessAt: signedIn ? '2026-12-08T13:05:00Z' : null,
  lastRun: null,
  counts: {},
  // A finished first import: the card of a connected source then offers "Manage".
  firstImport: { state: signedIn ? 'succeeded' : 'none', runAfter: null, endedAt: signedIn ? '2026-12-08T13:05:00Z' : null, counts: {} },
});

async function mock(page: Page, signIn: string[], signedIn: string[] = []) {
  await page.route('**/api/me', (r) => r.fulfill({ json: me }));
  await page.route('**/api/freshness', (r) => r.fulfill({ json: [] }));
  await page.route('**/api/auth/csrf', (r) => r.fulfill({ json: { token: 'x' } }));
  await page.route('**/api/admin/prebuilt-dashboards', (r) => r.fulfill({ json: { state: 'none' } }));
  await page.route('**/api/admin/connectors', (r) =>
    r.fulfill({ json: ['moco', 'teamos', 'jira', 'hubspot'].map((source) => card(source, signIn.includes(source), signedIn.includes(source))) }),
  );
}

const OLD_GRANT = 'AIAD saved the new access. HubSpot can still list the old AIAD connection. If the old connection was for another account, remove it in the settings of HubSpot.';
const REMOVE_WARNING =
  'AIAD deleted the stored access, but Notion did not confirm the end of it. Remove the AIAD connection in Notion under Settings, then Connections.';

const sizes = [
  ['1280', { width: 1280, height: 800 }],
  // A 1280 px window at 200% zoom has a 640 x 400 CSS pixel viewport (ADR-015).
  ['200pct', { width: 640, height: 400 }],
] as const;

const D2 = 'Sign in with the AIAD service user if your company has one. If not, use an admin account that stays in the company.';

for (const [label, viewport] of sizes) {
  test.describe(`${label}`, () => {
    test.use({ viewport, deviceScaleFactor: label === '200pct' ? 2 : 1 });

    const shot = async (page: Page, browserName: string, name: string) => {
      if (process.env.UPDATE_SCREENS !== '1' || browserName !== 'chromium') return;
      await page.getByRole('dialog').screenshot({ path: `../docs/design/screens/aiad-494/${name}-${label}.png` });
    };

    test(`[REQ-097] [REQ-089] [REQ-076] Connect with HubSpot first, then the API key path, by keyboard at ${label}`, async ({ page, browserName }) => {
      await mock(page, ['hubspot']);
      await page.goto('/admin/data-sources');
      await page.getByRole('button', { name: 'Connect HubSpot' }).click();
      const dialog = page.getByRole('dialog');
      await expect(dialog.getByRole('link', { name: 'Connect with HubSpot' })).toHaveAttribute('href', '/api/admin/connectors/hubspot/oauth/start');
      await expect(dialog.getByText(D2)).toBeVisible();
      await expect(dialog.getByRole('textbox', { name: 'Access token' })).toHaveCount(0);
      await expect(dialog.getByRole('button', { name: 'Next' })).toHaveCount(0);
      if (browserName === 'chromium') await checkAxe(page);
      await shot(page, browserName, 'step1-hubspot');
      await dialog.getByRole('button', { name: 'Use an API key instead' }).focus();
      await page.keyboard.press('Enter');
      await expect(dialog.getByRole('textbox', { name: 'Access token' })).toBeFocused();
      await expect(dialog.getByRole('button', { name: 'Next' })).toBeVisible();
      if (browserName === 'chromium') await checkAxe(page);
      await shot(page, browserName, 'step1-hubspot-key');
    });

    test(`[REQ-097] [REQ-076] the stopped return of Jira names the provider and leaves the URL clean at ${label}`, async ({ page, browserName }) => {
      await mock(page, ['jira']);
      await page.goto('/admin/data-sources?connect=jira&step=1&oauth=stopped');
      const dialog = page.getByRole('dialog');
      await expect(dialog.getByText('You stopped the Jira connection.')).toBeVisible();
      await expect(dialog.getByText('AIAD saved nothing. Connect with Jira again, or use an API key.')).toBeVisible();
      await expect(dialog.getByRole('link', { name: 'Connect with Jira' })).toBeVisible();
      await expect(dialog.getByRole('alert').filter({ hasText: 'You stopped the Jira connection.' })).toBeFocused();
      await expect.poll(() => new URL(page.url()).search).toBe('');
      if (browserName === 'chromium') await checkAxe(page);
      await shot(page, browserName, 'jira-stopped');
    });

    test(`[REQ-097] [REQ-076] the failed return of HubSpot names the provider at ${label}`, async ({ page, browserName }) => {
      await mock(page, ['hubspot']);
      await page.goto('/admin/data-sources?connect=hubspot&step=1&oauth=failed');
      const dialog = page.getByRole('dialog');
      await expect(dialog.getByText('The HubSpot connection did not work.')).toBeVisible();
      await expect(dialog.getByText('AIAD saved nothing. Connect with HubSpot again, or use an API key.')).toBeVisible();
      await expect.poll(() => new URL(page.url()).search).toBe('');
      if (browserName === 'chromium') await checkAxe(page);
      await shot(page, browserName, 'hubspot-failed');
    });

    test(`[REQ-095] [REQ-097] [REQ-076] the return with revoke=failed warns about the old connection at ${label}`, async ({ page, browserName }) => {
      await mock(page, ['hubspot'], ['hubspot']);
      await page.route('**/api/admin/connectors/hubspot/test', (r) =>
        r.fulfill({ json: { ok: true, failureClass: null, entity: null, message: 'ok', readable: ['owners', 'companies', 'deals'] } }),
      );
      await page.goto('/admin/data-sources?connect=hubspot&step=2&revoke=failed');
      const dialog = page.getByRole('dialog');
      await expect(dialog.getByText('The access works. AIAD stored it.')).toBeVisible();
      await expect(dialog.getByRole('alert').filter({ hasText: 'The old connection can still be active.' })).toContainText(OLD_GRANT);
      await expect.poll(() => new URL(page.url()).search).toBe('');
      if (browserName === 'chromium') await checkAxe(page);
      await shot(page, browserName, 'hubspot-old-grant');
    });

    test(`[REQ-076] a dialog body that scrolls and holds no control is a tab stop, and only then, at ${label}`, async ({ page }) => {
      await mock(page, ['hubspot'], ['hubspot']);
      await page.route('**/api/admin/connectors/hubspot/test', (r) =>
        r.fulfill({ json: { ok: true, failureClass: null, entity: null, message: 'ok', readable: ['owners', 'companies', 'deals'] } }),
      );
      await page.goto('/admin/data-sources?connect=hubspot&step=2&revoke=failed');
      const dialog = page.getByRole('dialog');
      await expect(dialog.getByText('The old connection can still be active.')).toBeVisible();
      const stop = dialog.locator('[role="group"][tabindex="0"]');
      if (label !== '200pct') {
        // The two messages fit: the body does not scroll, so it is no tab stop.
        await expect(stop).toHaveCount(0);
        return;
      }
      // At 200% zoom the body scrolls and holds text only: the keyboard reaches it and it has the dialog name.
      await expect(stop).toHaveCount(1);
      await expect(stop).toHaveAccessibleName(/Connect HubSpot/);
      for (let i = 0; i < 4 && !(await stop.evaluate((el) => el === document.activeElement)); i += 1) await page.keyboard.press('Tab');
      await expect(stop).toBeFocused();
      // A larger window ends the scroll: the tab stop goes away.
      await page.setViewportSize({ width: 1280, height: 800 });
      await expect(stop).toHaveCount(0);
    });

    test(`[REQ-095] [REQ-076] "Remove access" with a warning of the server shows it on the page at ${label}`, async ({ page, browserName }) => {
      await mock(page, ['teamos'], ['teamos']);
      await page.route('**/api/admin/sync-runs**', (r) => r.fulfill({ json: [] }));
      await page.route('**/api/admin/connectors/teamos/reconcile/stopped', (r) => r.fulfill({ status: 404, json: {} }));
      await page.route('**/api/admin/excluded-pages**', (r) => r.fulfill({ json: [] }));
      await page.route('**/api/admin/connectors/teamos/credentials', (r) => r.fulfill({ json: { warning: REMOVE_WARNING } }));
      await page.goto('/admin/data-sources');
      await page.getByRole('button', { name: 'Manage Notion' }).click();
      const dialog = page.getByRole('dialog');
      await dialog.getByRole('button', { name: 'Remove access' }).click();
      await dialog.getByRole('button', { name: 'Remove access' }).click();
      await expect(dialog).toHaveCount(0);
      const alert = page.getByRole('alert').filter({ hasText: 'Remove the AIAD connection in the source too.' });
      await expect(alert).toContainText(REMOVE_WARNING);
      if (browserName === 'chromium') await checkAxe(page);
      if (process.env.UPDATE_SCREENS === '1' && browserName === 'chromium') {
        await alert.screenshot({ path: `../docs/design/screens/aiad-494/remove-warning-${label}.png` });
      }
      await alert.getByRole('button', { name: 'Close the message' }).focus();
      await page.keyboard.press('Enter');
      await expect(alert).toHaveCount(0);
    });

    test(`[REQ-097] [REQ-100] a source without a sign-in shows the key fields only at ${label}`, async ({ page }) => {
      await mock(page, []);
      await page.goto('/admin/data-sources?connect=jira&step=1&oauth=failed');
      await expect(page.getByRole('button', { name: 'Connect Jira' })).toBeVisible();
      await expect(page.getByRole('dialog')).toHaveCount(0);
      await page.getByRole('button', { name: 'Connect Jira' }).click();
      const dialog = page.getByRole('dialog');
      await expect(dialog.getByRole('textbox', { name: 'Jira site address' })).toBeVisible();
      await expect(dialog.getByText(/Connect with/)).toHaveCount(0);
    });
  });
}
