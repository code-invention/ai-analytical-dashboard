import { test, expect, type Page } from '@playwright/test';
import { checkAxe } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['admin'] };
const suggestion = (id: string, record: string, source: string) => ({
  id,
  entityType: 'project',
  aiadRecord: { id: 'p1', name: 'Portal Demo' },
  sourceRecord: { source, sourceId: id, name: record },
  confidence: 0.88,
  reason: 'The names match.',
});

async function mockApi(page: Page, state: 'full' | 'empty' | 'error' = 'full') {
  let suggestions =
    state === 'full' ? [suggestion('a', 'Portal Build', 'moco'), suggestion('b', 'Portal App', 'jira')] : [];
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
  await page.route('**/api/admin/link-suggestions', (r) =>
    state === 'error' ? r.fulfill({ status: 500, json: {} }) : r.fulfill({ json: suggestions }),
  );
  await page.route('**/api/admin/link-suggestions/*/*', (r) => {
    suggestions = suggestions.filter((s) => !r.request().url().includes(`/${s.id}/`));
    return r.fulfill({ status: 204 });
  });
  await page.route('**/api/admin/registry/projects/unlinked-records', (r) =>
    r.fulfill({
      json:
        state === 'full'
          ? [
              { source: 'moco', sourceId: 'm1', name: 'Intranet Demo' },
              { source: 'jira', sourceId: 'j1', name: 'Mobile Demo' },
            ]
          : [],
    }),
  );
  await page.route('**/api/admin/registry/projects', (r) =>
    r.fulfill({
      json:
        state === 'full'
          ? [
              {
                id: 'p1',
                name: 'Portal Demo',
                clientId: null,
                links: [{ source: 'jira', sourceId: 'j0', name: 'PORTAL' }],
              },
            ]
          : [],
    }),
  );
  await page.route('**/api/admin/registry/projects/p1/links', (r) => r.fulfill({ status: 201, json: {} }));
}

for (const [label, viewport, scale] of [
  ['1280', { width: 1280, height: 800 }, 1],
  // A 1280 px window at 200% zoom has a 640 x 400 CSS pixel viewport (ADR-015).
  ['200pct', { width: 640, height: 400 }, 2],
] as const) {
  for (const state of ['full', 'empty', 'error', 'dialog'] as const) {
    test(`[REQ-017] [REQ-076] project mapping ${state} at ${label}`, async ({ browser, browserName }) => {
      test.skip(browserName !== 'chromium', 'Chromium screenshots only');
      const context = await browser.newContext({
        viewport,
        deviceScaleFactor: scale,
      });
      const page = await context.newPage();
      await mockApi(page, state === 'dialog' ? 'full' : state);
      await page.goto('/admin/mapping/projects');
      await expect(page.getByRole('heading', { level: 1, name: 'Map projects' })).toBeVisible();
      if (state === 'dialog') {
        await page.getByRole('button', { name: 'Link to a project for Mobile Demo' }).click();
        await expect(page.getByRole('dialog')).toBeVisible();
      } else if (state === 'error') {
        await expect(page.getByText('Could not load the link suggestions.')).toBeVisible();
      } else {
        await expect(page.getByRole('table').first().or(page.getByText('No link suggestions'))).toBeVisible();
      }
      await page.screenshot({
        path: `test-results/screens/aiad-387-${state}-${label}.png`,
        fullPage: true,
      });
      await context.close();
    });
  }
}

test('[REQ-076] [REQ-017] a keyboard-only walk confirms, creates and links, with axe on the page and the dialog', async ({
  page,
  browserName,
}) => {
  await mockApi(page);
  await page.goto('/admin/mapping/projects');
  if (browserName === 'chromium') await checkAxe(page);
  const confirm = page.getByRole('button', {
    name: 'Confirm link of Portal Build to Portal Demo',
  });
  await confirm.focus();
  await page.keyboard.press('Tab');
  await expect(
    page.getByRole('button', {
      name: 'Reject link of Portal Build to Portal Demo',
    }),
  ).toBeFocused();
  await page.keyboard.press('Shift+Tab');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('status').filter({ hasText: 'Portal Build is linked to Portal Demo.' })).toBeVisible();
  const create = page.getByRole('button', {
    name: 'Create project from Intranet Demo',
  });
  await create.focus();
  await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'Link to a project for Intranet Demo' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('dialog')).toBeVisible();
  if (browserName === 'chromium') await checkAxe(page);
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog')).toBeHidden();
  await expect(page.getByRole('button', { name: 'Link to a project for Intranet Demo' })).toBeFocused();
});
