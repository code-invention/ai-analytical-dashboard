import { test, expect, type Locator, type Page } from '@playwright/test';
import { checkAxe } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['admin'] };

async function mockApi(page: Page, state: 'full' | 'empty' | 'error' = 'full') {
  let people =
    state === 'full'
      ? [
          {
            id: 'q1',
            name: 'Grace Example',
            email: 'grace@example.test',
            sources: ['jira'],
          },
          {
            id: 'q2',
            name: 'Alan Sample',
            email: 'alan@example.test',
            sources: [],
          },
        ]
      : [];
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
  await page.route('**/api/admin/people/unmatched', (r) =>
    state === 'error' ? r.fulfill({ status: 500, json: {} }) : r.fulfill({ json: people }),
  );
  await page.route('**/api/admin/people/*/identities', (r) => {
    people = people.filter((p) => !r.request().url().includes(`/${p.id}/`));
    return r.fulfill({ json: { personId: 'q1', identities: 1 } });
  });
}

for (const [label, viewport, scale] of [
  ['1280', { width: 1280, height: 800 }, 1],
  // A 1280 px window at 200% zoom has a 640 x 400 CSS pixel viewport (ADR-015).
  ['200pct', { width: 640, height: 400 }, 2],
] as const) {
  for (const state of ['full', 'empty', 'error', 'dialog'] as const) {
    test(`[REQ-018] [REQ-076] people mapping ${state} at ${label}`, async ({ browser, browserName }) => {
      test.skip(browserName !== 'chromium', 'Chromium screenshots only');
      const context = await browser.newContext({
        viewport,
        deviceScaleFactor: scale,
      });
      const page = await context.newPage();
      await mockApi(page, state === 'dialog' ? 'full' : state);
      await page.goto('/admin/mapping/people');
      await expect(page.getByRole('heading', { level: 1, name: 'Map people' })).toBeVisible();
      if (state === 'dialog') {
        await page.getByRole('button', { name: 'Set identities for Alan Sample' }).click();
        await expect(page.getByRole('dialog')).toBeVisible();
      } else if (state === 'error') {
        await expect(page.getByText('Could not load the unmatched people.')).toBeVisible();
      } else {
        await expect(page.getByRole('table').or(page.getByText('No unmatched people'))).toBeVisible();
      }
      await page.screenshot({
        path: `test-results/screens/aiad-388-${state}-${label}.png`,
        fullPage: true,
      });
      await context.close();
    });
  }
}

// Presses Tab until the target has the focus; fails after a few presses.
async function tabTo(page: Page, target: Locator) {
  for (let i = 0; i < 30; i += 1) {
    await page.keyboard.press('Tab');
    if (await target.evaluate((el) => el === document.activeElement)) return;
  }
  await expect(target).toBeFocused();
}

test('[REQ-076] [REQ-018] a keyboard-only walk sets identities, with axe on the page and the dialog', async ({
  page,
  browserName,
}) => {
  await mockApi(page);
  await page.goto('/admin/mapping/people');
  if (browserName === 'chromium') await checkAxe(page);
  const trigger = page.getByRole('button', {
    name: 'Set identities for Grace Example',
  });
  await trigger.focus();
  await page.keyboard.press('Enter');
  const dialog = page.getByRole('dialog');
  await expect(dialog).toBeVisible();
  if (browserName === 'chromium') await checkAxe(page);

  // Cancel with the keyboard gives the focus back to the trigger.
  await tabTo(page, dialog.getByRole('button', { name: 'Cancel' }));
  await page.keyboard.press('Enter');
  await expect(dialog).toBeHidden();
  await expect(trigger).toBeFocused();

  await page.keyboard.press('Enter');
  await tabTo(page, dialog.getByLabel('Jira ID'));
  await page.keyboard.type('j-100');
  await tabTo(page, dialog.getByRole('button', { name: 'Save identities' }));
  await page.keyboard.press('Enter');
  await expect(
    page.getByRole('group', { name: 'Notifications' }).filter({ hasText: 'The identities of Grace Example are saved.' }),
  ).toBeVisible();
  await expect(dialog).toBeHidden();
  await expect(page.getByRole('heading', { level: 2, name: 'Unmatched people' })).toBeFocused();
});

test('[REQ-076] [REQ-018] the "Map people" link of the Data sources page is reachable with the keyboard', async ({
  page,
}) => {
  await mockApi(page);
  await page.route('**/api/admin/connectors', (r) => r.fulfill({ json: [] }));
  await page.route('**/api/admin/prebuilt-dashboards', (r) => r.fulfill({ json: { state: 'none' } }));
  await page.route('**/api/admin/registry/clients/review**', (r) => r.fulfill({ json: { records: [] } }));
  await page.goto('/admin/data-sources');
  const link = page.getByRole('link', { name: 'Map people' });
  await expect(link).toBeVisible();
  await tabTo(page, link);
  await page.keyboard.press('Enter');
  await expect(page.getByRole('heading', { level: 1, name: 'Map people' })).toBeVisible();
});
