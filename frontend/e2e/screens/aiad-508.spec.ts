import { test, expect, type Page } from '@playwright/test';
import { checkAxe } from '../support/screens';

// The Jira site choice of step 2 after a sign-in (AIAD-508). Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['admin'] };
const me = { userId: 'u1', name: 'Ada Lovelace', email: 'ada@example.test', roles: ['admin'], activeTenant: tenant, tenants: [tenant] };
const ALPHA = { id: 'aaaaaaaa-0000-4000-8000-000000000001', url: 'https://synthetic.atlassian.net', selectionKept: true };
const BETA = { id: 'bbbbbbbb-0000-4000-8000-000000000002', url: 'https://other-synthetic.atlassian.net', selectionKept: false };

const jira = (cloudId?: string) => ({
  source: 'jira',
  enabled: false,
  accessKind: 'oauth',
  oauthAvailable: true,
  filters: cloudId ? { cloudId } : {},
  paused: false,
  status: 'connected',
  lastSuccessAt: null,
  lastRun: null,
  counts: {},
  firstImport: { state: 'none', runAfter: null, endedAt: null, counts: {} },
});

async function mock(page: Page, sites: { status: number; json: unknown }, cloudId?: string) {
  await page.route('**/api/me', (r) => r.fulfill({ json: me }));
  await page.route('**/api/freshness', (r) => r.fulfill({ json: [] }));
  await page.route('**/api/auth/csrf', (r) => r.fulfill({ json: { token: 'x' } }));
  await page.route('**/api/admin/prebuilt-dashboards', (r) => r.fulfill({ json: { state: 'none' } }));
  await page.route('**/api/admin/connectors', (r) => r.fulfill({ json: [jira(cloudId)] }));
  await page.route('**/api/admin/connectors/jira/sites', (r) => r.fulfill(sites));
  await page.route('**/api/admin/connectors/jira/test', (r) =>
    r.fulfill({ json: { ok: true, failureClass: null, entity: null, message: 'ok', readable: ['projects', 'issues'] } }),
  );
}

const sizes = [
  ['1280', { width: 1280, height: 800 }],
  // A 1280 px window at 200% zoom has a 640 x 400 CSS pixel viewport (ADR-015).
  ['200pct', { width: 640, height: 400 }],
] as const;

for (const [label, viewport] of sizes) {
  test.describe(`${label}`, () => {
    test.use({ viewport, deviceScaleFactor: label === '200pct' ? 2 : 1 });

    const shot = async (page: Page, browserName: string, name: string) => {
      if (process.env.UPDATE_SCREENS !== '1' || browserName !== 'chromium') return;
      await page.getByRole('dialog').screenshot({ path: `../docs/design/screens/aiad-508/${name}-${label}.png` });
    };

    test(`[REQ-097] [REQ-076] the site choice with two sites, by keyboard at ${label}`, async ({ page, browserName }) => {
      await mock(page, { status: 200, json: [ALPHA, BETA] });
      await page.goto('/admin/data-sources?connect=jira&step=2');
      const dialog = page.getByRole('dialog');
      await expect(dialog.getByRole('radio')).toHaveCount(2);
      await expect(dialog.getByRole('radio', { name: ALPHA.url })).not.toBeChecked();
      await expect(dialog.getByText('AIAD starts the project selection again for this site.')).toBeVisible();
      await expect(dialog.getByRole('heading', { name: /Connect Jira/ })).toBeFocused();
      if (browserName === 'chromium') await checkAxe(page);
      await shot(page, browserName, 'site-choice');
      await dialog.getByRole('button', { name: 'Use this site' }).click();
      await expect(dialog.getByText('Select a Jira site.')).toBeVisible();
      if (browserName === 'chromium') await checkAxe(page);
      await shot(page, browserName, 'site-message');
      await dialog.getByRole('radio', { name: ALPHA.url }).focus();
      await page.keyboard.press('ArrowDown');
      await expect(dialog.getByRole('radio', { name: BETA.url })).toBeChecked();
    });

    test(`[REQ-097] the stored site shows its address and the test runs at ${label}`, async ({ page, browserName }) => {
      await mock(page, { status: 200, json: [ALPHA] }, ALPHA.id);
      await page.goto('/admin/data-sources?connect=jira&step=2');
      const dialog = page.getByRole('dialog');
      await expect(dialog.getByText(`Jira site: ${ALPHA.url}`)).toBeVisible();
      await expect(dialog.getByText('The access works. AIAD stored it.')).toBeVisible();
      if (browserName === 'chromium') await checkAxe(page);
      await shot(page, browserName, 'site-stored');
    });

    test(`[REQ-097] an Atlassian account with no Jira site at ${label}`, async ({ page, browserName }) => {
      await mock(page, { status: 200, json: [] });
      await page.goto('/admin/data-sources?connect=jira&step=2');
      const dialog = page.getByRole('dialog');
      await expect(dialog.getByText(/has no Jira site/)).toBeVisible();
      if (browserName === 'chromium') await checkAxe(page);
      await shot(page, browserName, 'site-empty');
    });

    test(`[REQ-097] a list call that fails shows the message and "Try again" at ${label}`, async ({ page, browserName }) => {
      await mock(page, { status: 409, json: { detail: 'The Jira access ended. Connect Jira again.' } });
      await page.goto('/admin/data-sources?connect=jira&step=2');
      const dialog = page.getByRole('dialog');
      await expect(dialog.getByText('The Jira access ended. Connect Jira again.')).toBeVisible();
      await expect(dialog.getByRole('button', { name: 'Try again' })).toBeVisible();
      if (browserName === 'chromium') await checkAxe(page);
      await shot(page, browserName, 'site-failed');
    });
  });
}

for (const [label, viewport] of sizes) {
  test.describe(`step 1 at ${label}`, () => {
    test.use({ viewport, deviceScaleFactor: label === '200pct' ? 2 : 1 });

    test(`[REQ-097] [REQ-089] step 1 for Jira shows the Atlassian note under the text of decision D2 at ${label}`, async ({ page, browserName }) => {
      await page.route('**/api/me', (r) => r.fulfill({ json: me }));
      await page.route('**/api/freshness', (r) => r.fulfill({ json: [] }));
      await page.route('**/api/auth/csrf', (r) => r.fulfill({ json: { token: 'x' } }));
      await page.route('**/api/admin/prebuilt-dashboards', (r) => r.fulfill({ json: { state: 'none' } }));
      await page.route('**/api/admin/connectors', (r) => r.fulfill({ json: [{ ...jira(), status: 'not_connected', accessKind: null }] }));
      await page.goto('/admin/data-sources');
      await page.getByRole('button', { name: 'Connect Jira' }).click();
      const dialog = page.getByRole('dialog');
      await expect(dialog.getByText('The Atlassian approval page says that Atlassian did not review the app.')).toBeVisible();
      if (browserName === 'chromium') await checkAxe(page);
      if (process.env.UPDATE_SCREENS === '1' && browserName === 'chromium') {
        await dialog.screenshot({ path: `../docs/design/screens/aiad-508/step1-jira-${label}.png` });
      }
    });
  });
}
