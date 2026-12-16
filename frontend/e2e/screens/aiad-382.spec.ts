import { test, expect, type Page } from '@playwright/test';
import { checkAxe } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['admin'] };
const done = { state: 'succeeded', runAfter: null, endedAt: '2026-12-08T13:05:00Z', counts: {} };
const card = (source: string, extra = {}) => ({
  source,
  enabled: true,
  hasCredentials: true,
  filters: {},
  paused: false,
  status: 'connected',
  lastSuccessAt: '2026-12-08T13:05:00Z',
  lastRun: null,
  counts: {},
  firstImport: done,
  ...extra,
});
const runs = [
  { id: 'r1', kind: 'incremental', status: 'failed', startedAt: '2026-12-08T13:00:00Z', endedAt: null, message: 'x', recordsWritten: 0 },
  { id: 'r2', kind: 'backfill', status: 'success', startedAt: '2026-12-07T13:00:00Z', endedAt: null, message: null, recordsWritten: 1200 },
];

async function mockApi(page: Page, stopped = false, jiraSaved: string[] = []) {
  const me = { userId: 'u1', name: 'Ada Lovelace', email: 'ada@example.test', roles: ['admin'], activeTenant: tenant, tenants: [tenant] };
  await page.route('**/api/me', (r) => r.fulfill({ json: me }));
  await page.route('**/api/freshness', (r) => r.fulfill({ json: [] }));
  await page.route('**/api/auth/csrf', (r) => r.fulfill({ json: { token: 'x' } }));
  await page.route('**/api/admin/registry/clients/review**', (r) => r.fulfill({ json: { records: [] } }));
  await page.route('**/api/admin/connectors', (r) =>
    r.fulfill({
      json: [
        card('moco', { status: 'sync_failed', lastRun: { status: 'failed', message: 'MOCO rejected the access. Replace the access.' } }),
        card('teamos', { status: 'not_connected' }),
        card('jira', { filters: { projects: jiraSaved } }),
        card('hubspot'),
      ],
    }),
  );
  await page.route('**/api/admin/connectors/jira/projects', (r) =>
    r.fulfill({ json: [{ key: 'AAA', name: 'Alpha', selected: true, selectable: true }] }),
  );
  await page.route('**/api/admin/sync-runs**', (r) => r.fulfill({ json: runs }));
  await page.route('**/api/admin/connectors/*/reconcile/stopped', (r) =>
    stopped
      ? r.fulfill({ json: { runId: '11111111-1111-4111-8111-111111111111', entities: { user: { stored: 50, toDelete: 40 } } } })
      : r.fulfill({ status: 404, json: {} }),
  );
}

for (const [label, viewport, scale] of [
  ['1280', { width: 1280, height: 800 }, 1],
  // A 1280 px window at 200% zoom has a 640 x 400 CSS pixel viewport (ADR-015).
  ['200pct', { width: 640, height: 400 }, 2],
] as const) {
  for (const [state, stopped] of [['runs', false], ['cleanup', true], ['remove', false], ['cleanup-confirm', true]] as const) {
    test(`[REQ-095] [REQ-058] Manage panel ${state} at ${label}`, async ({ browser, browserName }) => {
      test.skip(browserName !== 'chromium', 'Chromium screenshots only');
      const context = await browser.newContext({ viewport, deviceScaleFactor: scale });
      const page = await context.newPage();
      await mockApi(page, stopped);
      await page.goto('/admin/data-sources');
      await page.getByRole('button', { name: 'Manage MOCO' }).click();
      await expect(page.getByRole('table')).toBeVisible();
      if (state === 'cleanup-confirm') {
        await page.getByRole('button', { name: 'Confirm the cleanup' }).click();
        await expect(page.getByRole('button', { name: 'Keep the records' })).toBeFocused();
      }
      if (state === 'remove') {
        await page.getByRole('button', { name: 'Remove access' }).click();
        await expect(page.getByText(/The data that AIAD saved stays/)).toBeVisible();
      }
      await page.screenshot({ path: `test-results/screens/aiad-382-${state}-${label}.png` });
      await context.close();
    });
  }
}

test('[REQ-095] [REQ-076] Manage by keyboard: open, axe, every action reachable, "Remove access" warning, Escape back, focus returns', async ({
  page,
  browserName,
}) => {
  await mockApi(page, true);
  await page.goto('/admin/data-sources');
  const opener = page.getByRole('button', { name: 'Manage MOCO' });
  await opener.focus();
  await page.keyboard.press('Enter');
  const dialog = page.getByRole('dialog', { name: 'Manage MOCO' });
  await expect(dialog).toBeVisible();
  if (browserName !== 'firefox') await checkAxe(page);

  // MOCO has nothing to choose: "Change what to sync" shows for TeamOS and Jira only.
  await expect(dialog.getByRole('button', { name: 'Change what to sync' })).toHaveCount(0);
  for (const name of ['Confirm the cleanup', 'Test again', 'Replace access', 'Pause sync', 'Remove access']) {
    const button = dialog.getByRole('button', { name });
    for (let i = 0; i < 12 && !(await button.evaluate((el) => el === document.activeElement)); i++) await page.keyboard.press('Tab');
    await expect(button).toBeFocused();
  }
  await page.keyboard.press('Enter');
  await expect(dialog.getByText(/The data that AIAD saved stays/)).toBeVisible();
  await expect(dialog.getByRole('button', { name: 'Keep access' })).toBeFocused();
  if (browserName !== 'firefox') await checkAxe(page);
  // Escape in the warning closes only the warning: the main view and the focus on "Remove access" come back.
  await page.keyboard.press('Escape');
  await expect(dialog).toBeVisible();
  await expect(dialog.getByRole('button', { name: 'Remove access' })).toBeFocused();
  // Open the warning again: with the focus on "Keep access", Enter closes it and the focus returns to "Remove access".
  await page.keyboard.press('Enter');
  await expect(dialog.getByRole('button', { name: 'Keep access' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(dialog.getByRole('button', { name: 'Remove access' })).toBeFocused();
  // The cleanup has its own confirmation, with the focus on "Keep the records".
  await dialog.getByRole('button', { name: 'Confirm the cleanup' }).focus();
  await page.keyboard.press('Enter');
  await expect(dialog.getByRole('button', { name: 'Keep the records' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(dialog.getByRole('button', { name: 'Confirm the cleanup' })).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
  await expect(opener).toBeFocused();
});

for (const [label, viewport, scale] of [
  ['1280', { width: 1280, height: 800 }, 1],
  ['200pct', { width: 640, height: 400 }, 2],
] as const) {
  test(`[REQ-091] Jira step with a saved project that AIAD cannot list at ${label}`, async ({ browser, browserName }) => {
    test.skip(browserName !== 'chromium', 'Chromium screenshots only');
    const context = await browser.newContext({ viewport, deviceScaleFactor: scale });
    const page = await context.newPage();
    await mockApi(page, false, ['AAA', 'OLD']);
    await page.goto('/admin/data-sources');
    await page.getByRole('button', { name: 'Manage Jira' }).click();
    await page.getByRole('button', { name: 'Change what to sync' }).click();
    await expect(page.getByRole('checkbox', { name: 'Remove OLD' })).toBeVisible();
    await page.getByRole('checkbox', { name: 'Remove OLD' }).scrollIntoViewIfNeeded();
    await page.screenshot({ path: `test-results/screens/aiad-382-jira-unlisted-${label}.png` });
    await context.close();
  });
}

test('[REQ-091] [REQ-076] Jira unlisted project by keyboard: Tab to "Remove OLD", Space toggles it, axe', async ({ page, browserName }) => {
  await mockApi(page, false, ['AAA', 'OLD']);
  await page.goto('/admin/data-sources');
  await page.getByRole('button', { name: 'Manage Jira' }).focus();
  await page.keyboard.press('Enter');
  const change = page.getByRole('button', { name: 'Change what to sync' });
  for (let i = 0; i < 12 && !(await change.evaluate((el) => el === document.activeElement)); i++) await page.keyboard.press('Tab');
  await page.keyboard.press('Enter');
  const remove = page.getByRole('checkbox', { name: 'Remove OLD' });
  await expect(remove).toBeVisible();
  // A button that turns from disabled to enabled fades its colour: wait for the end of it.
  await expect(page.getByRole('button', { name: 'Next' })).toBeEnabled();
  await page.waitForTimeout(500);
  if (browserName !== 'firefox') await checkAxe(page);
  for (let i = 0; i < 12 && !(await remove.evaluate((el) => el === document.activeElement)); i++) await page.keyboard.press('Tab');
  await expect(remove).toBeFocused();
  await page.keyboard.press('Space');
  await expect(remove).toBeChecked();
});
