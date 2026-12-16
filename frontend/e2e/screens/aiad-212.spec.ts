import { test, expect, type Page } from '@playwright/test';
import { checkAxe } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['admin'] };
const KINDS: Record<string, string> = { contact: 'config', sources: 'config', entraGroups: 'config', excludedPages: 'config', connectSources: 'data', firstImport: 'data', reviewClients: 'data', standardDashboards: 'data' };
const checklist = (open: string[]) => ({
  status: open.some((k) => KINDS[k] === 'config') ? 'onboarding' : 'live',
  complete: !open.some((k) => KINDS[k] === 'config'),
  contactName: open.includes('contact') ? '' : 'Ada Example',
  contactEmail: open.includes('contact') ? '' : 'ada@example.test',
  plannedSources: open.includes('sources') ? [] : ['moco', 'jira'],
  excludedPagesReviewed: !open.includes('excludedPages'),
  items: Object.keys(KINDS).map((key) => ({ key, kind: KINDS[key], state: open.includes(key) ? 'open' : 'done', href: null })),
});
const OPEN = checklist(['contact', 'excludedPages', 'firstImport', 'reviewClients']);
const connectors = [{ source: 'moco', enabled: false, status: 'not_connected', paused: false, lastSuccessAt: null, lastRun: null, counts: {}, firstImport: { state: 'none', runAfter: null } }];

async function mockApi(page: Page, body: unknown, status = 200, delayMs = 0) {
  const me = { userId: 'u1', name: 'Ada Lovelace', email: 'ada@example.test', roles: ['admin'], activeTenant: tenant, tenants: [tenant] };
  await page.route('**/api/me', (r) => r.fulfill({ json: me }));
  await page.route('**/api/freshness', (r) => r.fulfill({ json: [] }));
  await page.route('**/api/auth/csrf', (r) => r.fulfill({ json: { token: 'x' } }));
  await page.route('**/api/admin/prebuilt-dashboards', (r) => r.fulfill({ json: { state: 'none' } }));
  await page.route('**/api/admin/connectors', (r) => r.fulfill({ json: connectors }));
  await page.route('**/api/admin/onboarding-checklist', async (r) => {
    if (r.request().method() === 'PUT') return r.fulfill({ json: checklist([]) });
    if (delayMs) await new Promise((res) => setTimeout(res, delayMs));
    return r.fulfill({ status, json: body });
  });
}

const STATES = [
  ['open', '/admin/onboarding', OPEN, 200, 0, 'Setup is not complete'],
  ['complete', '/admin/onboarding', checklist([]), 200, 0, 'Setup is complete'],
  ['error', '/admin/onboarding', {}, 500, 0, 'Could not load the checklist.'],
  ['blocked-data-sources', '/admin/data-sources', OPEN, 200, 0, 'Finish these setup items first'],
  ['finish-setup', '/admin/onboarding', { ...checklist([]), status: 'onboarding', complete: true }, 200, 0, 'All setup items are done'],
  ['live-open', '/admin/onboarding', { ...checklist(['contact', 'sources', 'excludedPages']), status: 'live' }, 200, 0, 'Your workspace is live, and some setup items are open'],
] as const;

for (const [label, viewport, scale] of [
  ['1280', { width: 1280, height: 800 }, 1],
  // A 1280 px window at 200% zoom has a 640 x 400 CSS pixel viewport (ADR-015).
  ['200pct', { width: 640, height: 400 }, 2],
] as const) {
  for (const [state, path, body, status, delay, text] of STATES) {
    test(`[REQ-085] [REQ-088] [REQ-076] ${state} at ${label}`, async ({ browser, browserName }) => {
      test.skip(browserName !== 'chromium', 'Chromium screenshots only');
      const context = await browser.newContext({ viewport, deviceScaleFactor: scale });
      const page = await context.newPage();
      await mockApi(page, body, status, delay);
      await page.goto(path);
      await expect(page.getByText(text).first()).toBeVisible();
      await page.screenshot({ path: `test-results/screens/aiad-212-${state}-${label}.png`, fullPage: true });
      await checkAxe(page);
      await context.close();
    });
  }

  test(`[REQ-085] [REQ-076] invalid email at ${label}`, async ({ browser, browserName }) => {
    test.skip(browserName !== 'chromium', 'Chromium screenshots only');
    const context = await browser.newContext({ viewport, deviceScaleFactor: scale });
    const page = await context.newPage();
    await mockApi(page, OPEN);
    await page.goto('/admin/onboarding');
    await page.getByLabel('Contact email').fill('ada@example');
    await page.getByRole('button', { name: 'Save' }).click();
    await expect(page.getByText('Enter a valid email address')).toBeVisible();
    await page.screenshot({ path: `test-results/screens/aiad-212-invalid-email-${label}.png`, fullPage: true });
    await checkAxe(page);
    await context.close();
  });
}

for (const [label, viewport, scale] of [
  ['1280', { width: 1280, height: 800 }, 1],
  ['200pct', { width: 640, height: 400 }, 2],
] as const) {
  test(`[REQ-085] [REQ-076] loading state at ${label}`, async ({ browser, browserName }) => {
    test.skip(browserName !== 'chromium', 'Chromium screenshots only');
    const context = await browser.newContext({ viewport, deviceScaleFactor: scale });
    const page = await context.newPage();
    await mockApi(page, OPEN, 200, 1500);
    await page.goto('/admin/onboarding');
    await expect(page.getByRole('heading', { level: 1, name: 'Onboarding' })).toBeVisible();
    await page.screenshot({ path: `test-results/screens/aiad-212-loading-${label}.png` });
    await checkAxe(page);
    await context.close();
  });
}

test('[REQ-085] [REQ-076] a keyboard-only user fills in and saves the checklist', async ({ page }) => {
  await mockApi(page, OPEN);
  await page.goto('/admin/onboarding');
  await expect(page.getByText('Setup is not complete')).toBeVisible();
  const name = page.getByLabel('Contact name');
  // Tab from the page top until the first form control; every control on the way is a link.
  await page.locator('body').click({ position: { x: 0, y: 0 } });
  for (let i = 0; i < 60 && !(await name.evaluate((el) => el === document.activeElement)); i++) await page.keyboard.press('Tab');
  await expect(name).toBeFocused();
  await page.keyboard.type('Ada Example');
  await page.keyboard.press('Tab');
  await expect(page.getByLabel('Contact email')).toBeFocused();
  await page.keyboard.type('ada@example.test');
  await page.keyboard.press('Tab');
  await expect(page.getByRole('checkbox', { name: 'MOCO' })).toBeFocused();
  // The mock starts with MOCO planned: Space clears it, a second Space selects it again.
  await page.keyboard.press('Space');
  await expect(page.getByRole('checkbox', { name: 'MOCO' })).not.toBeChecked();
  await page.keyboard.press('Space');
  await expect(page.getByRole('checkbox', { name: 'MOCO' })).toBeChecked();
  for (const next of ['Jira', 'TeamOS', 'HubSpot', 'Claude', 'GitHub']) {
    await page.keyboard.press('Tab');
    await expect(page.getByRole('checkbox', { name: next })).toBeFocused();
  }
  // The open review item first offers the link to the list, then the checkbox.
  await page.keyboard.press('Tab');
  await expect(page.getByRole('link', { name: 'Open the excluded pages' })).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(page.getByRole('checkbox', { name: 'I reviewed the excluded pages.' })).toBeFocused();
  await page.keyboard.press('Space');
  await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'Save' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByText('Saved. Setup is complete and your workspace is live.')).toBeVisible();
});

test('[REQ-085] [REQ-076] the open data steps are links that the keyboard reaches', async ({ page }) => {
  await mockApi(page, OPEN);
  await page.goto('/admin/onboarding');
  const first = page.getByRole('link', { name: 'Open Data sources: Run the first import' });
  await first.focus();
  await expect(first).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(page.getByRole('link', { name: 'Open Data sources: Review clients' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/\/admin\/data-sources$/);
});
