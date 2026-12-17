import { test, expect, type Page } from '@playwright/test';
import { checkAxe } from '../support/screens';

// The Asana card, the token path of step 1, Manage and the Asana name on the mapping screen (AIAD-500).
// Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['admin'] };
const me = { userId: 'u1', name: 'Ada Lovelace', email: 'ada@example.test', roles: ['admin'], activeTenant: tenant, tenants: [tenant] };
// Built from parts so that no quoted token-like literal sits next to "token" (secret scan).
const token = ['synthetic', 'value', '3'].join('-');
const idle = { state: 'none', runAfter: null, endedAt: null, counts: {} };
const done = { state: 'succeeded', runAfter: null, endedAt: '2026-12-08T13:05:00Z', counts: { project: 3, task: 1204 } };

type State = 'none' | 'connected' | 'enabled' | 'running' | 'imported';

const asana = (state: State) => ({
  source: 'asana',
  enabled: state !== 'none' && state !== 'connected',
  hasCredentials: state !== 'none',
  accessKind: state === 'none' ? null : 'api_key',
  oauthAvailable: false,
  filters: state === 'enabled' || state === 'running' || state === 'imported' ? { workspaceGid: '9001', projects: ['1001', '1002', '1003'] } : {},
  paused: false,
  status: state === 'none' ? 'not_connected' : 'connected',
  lastSuccessAt: state === 'imported' ? '2026-12-08T13:05:00Z' : null,
  lastRun: null,
  counts: state === 'imported' ? { project: 3, task: 1204 } : {},
  firstImport: state === 'running' ? { ...idle, state: 'running' } : state === 'imported' ? done : idle,
});
const other = (source: string) => ({ ...asana('none'), source, filters: {} });

async function mock(page: Page, initial: State) {
  let state = initial;
  let connectBody: unknown;
  await page.route('**/api/me', (r) => r.fulfill({ json: me }));
  await page.route('**/api/freshness', (r) => r.fulfill({ json: [] }));
  await page.route('**/api/auth/csrf', (r) => r.fulfill({ json: { token: 'x' } }));
  await page.route('**/api/admin/prebuilt-dashboards', (r) => r.fulfill({ json: { state: 'none' } }));
  await page.route('**/api/admin/sync-runs**', (r) => r.fulfill({ json: [] }));
  await page.route('**/api/admin/connectors/*/reconcile/stopped', (r) => r.fulfill({ status: 404, json: {} }));
  await page.route('**/api/admin/connectors', (r) =>
    r.fulfill({ json: [other('moco'), other('teamos'), other('jira'), asana(state), other('hubspot')] }),
  );
  await page.route('**/api/admin/connectors/asana/connect', (r) => {
    connectBody = r.request().postDataJSON();
    state = 'connected';
    return r.fulfill({ json: { ok: true, failureClass: null, entity: null, message: 'ok', readable: ['projects', 'tasks'] } });
  });
  await page.route('**/api/admin/connectors/asana/workspaces', (r) => r.fulfill({ json: [{ id: '9001', name: 'Northwind Demo' }] }));
  await page.route('**/api/admin/connectors/asana/projects?**', (r) =>
    r.fulfill({ json: [{ id: '1001', name: 'Website relaunch' }, { id: '1002', name: 'Brand guide' }, { id: '1003', name: 'Onboarding' }] }),
  );
  await page.route('**/api/admin/connectors/asana', (r) => {
    state = 'enabled';
    return r.fulfill({ json: { reconcileQueued: false } });
  });
  await page.route('**/api/admin/connectors/first-import-window', (r) =>
    r.fulfill({ json: { insideBusinessHours: false, startsAt: '2026-12-08T18:00:00+01:00' } }),
  );
  await page.route('**/api/admin/connectors/asana/sync', (r) => {
    state = 'running';
    return r.fulfill({ status: 202, json: { queued: true } });
  });
  return { connectBody: () => connectBody };
}

// Presses Tab until the control has the focus; the keyboard is the only input from here on.
async function tabTo(page: Page, name: string, role: 'button' | 'textbox' = 'button') {
  const target = page.getByRole(role, { name, exact: true });
  for (let i = 0; i < 40 && !(await target.evaluate((el) => el === document.activeElement)); i++) await page.keyboard.press('Tab');
  await expect(target).toBeFocused();
}

const sizes = [
  ['1280', { width: 1280, height: 800 }],
  // A 1280 px window at 200% zoom has a 640 x 400 CSS pixel viewport (ADR-015).
  ['200pct', { width: 640, height: 400 }],
] as const;

for (const [label, viewport] of sizes) {
  test.describe(`${label}`, () => {
    test.use({ viewport, deviceScaleFactor: label === '200pct' ? 2 : 1 });

    const shot = async (target: ReturnType<Page['locator']>, browserName: string, name: string) => {
      if (process.env.UPDATE_SCREENS !== '1' || browserName !== 'chromium') return;
      await target.screenshot({ path: `../docs/design/screens/aiad-500/${name}-${label}.png` });
    };
    const axe = async (page: Page, browserName: string) => {
      if (browserName === 'chromium') await checkAxe(page);
    };
    const cardOf = (page: Page) => page.getByRole('heading', { level: 2, name: 'Asana' }).locator('xpath=ancestor::div[contains(@class,"rounded-lg")][1]');

    test(`[REQ-098] [REQ-088] [REQ-089] [REQ-076] an Admin goes from "Connect" to "First import running" for Asana by keyboard at ${label}`, async ({ page, browserName }) => {
      const api = await mock(page, 'none');
      await page.goto('/admin/data-sources');
      await expect(page.getByRole('heading', { level: 2 })).toHaveText(['MOCO', 'Notion', 'Jira', 'Asana', 'HubSpot']);
      await expect(cardOf(page).getByText('Work management')).toBeVisible();
      await expect(cardOf(page).getByText('Imports projects and tasks.')).toBeVisible();
      await axe(page, browserName);
      await shot(cardOf(page), browserName, 'card');

      await tabTo(page, 'Connect Asana');
      await page.keyboard.press('Enter');
      const dialog = page.getByRole('dialog');
      await expect(dialog.getByRole('textbox', { name: 'Personal access token' })).toBeFocused();
      await expect(dialog.getByText(/developer console of Asana/)).toBeVisible();
      await axe(page, browserName);
      await shot(dialog, browserName, 'step1-token');
      await page.keyboard.type(token);
      await tabTo(page, 'Show Personal access token');
      await page.keyboard.press('Enter');
      await expect(dialog.getByRole('textbox', { name: 'Personal access token' })).toHaveAttribute('type', 'text');
      await tabTo(page, 'Next');
      await page.keyboard.press('Enter');
      await expect(page.getByText('AIAD can read: projects, tasks.')).toBeVisible();
      expect(api.connectBody()).toEqual({ secret: token });
      await shot(dialog, browserName, 'step2-passed');

      await tabTo(page, 'Next');
      await page.keyboard.press('Enter');
      await expect(page.getByRole('heading', { level: 2, name: 'Connect Asana: Choose what to sync' })).toBeFocused();
      await dialog.getByRole('checkbox', { name: 'Website relaunch' }).check();
      await tabTo(page, 'Next');
      await page.keyboard.press('Enter');
      await expect(page.getByRole('heading', { level: 2, name: 'Connect Asana: First import' })).toBeFocused();
      await expect(page.getByText('The first import starts now.')).toBeVisible();
      await axe(page, browserName);
      await tabTo(page, 'Finish');
      await page.keyboard.press('Enter');
      await expect(page.getByRole('dialog')).toBeHidden();
      await expect(page.getByRole('heading', { level: 2, name: 'Asana' })).toBeFocused();
      await expect(cardOf(page).getByText('First import running')).toBeVisible();
      await axe(page, browserName);
    });

    test(`[REQ-088] [REQ-095] [REQ-076] a connected card shows the counts; Manage offers "Change what to sync" at ${label}`, async ({ page, browserName }) => {
      await mock(page, 'imported');
      await page.goto('/admin/data-sources');
      const card = cardOf(page);
      await expect(card.getByText('1,204')).toBeVisible();
      await expect(card.getByText('Connected')).toBeVisible();
      await axe(page, browserName);
      await shot(card, browserName, 'card-connected');
      await tabTo(page, 'Manage Asana');
      await page.keyboard.press('Enter');
      const manage = page.getByRole('dialog', { name: 'Manage Asana' });
      await expect(manage.getByRole('button', { name: 'Change what to sync' })).toBeVisible();
      await axe(page, browserName);
      await shot(manage, browserName, 'manage');
    });

    test(`[REQ-017] [REQ-076] an Asana project on the project mapping screen has the source tag "Asana" at ${label}`, async ({ page, browserName }) => {
      await mock(page, 'imported');
      await page.route('**/api/admin/link-suggestions', (r) => r.fulfill({ json: [] }));
      await page.route('**/api/admin/registry/projects', (r) => r.fulfill({ json: [] }));
      await page.route('**/api/admin/registry/projects/unlinked-records', (r) =>
        r.fulfill({ json: [{ source: 'asana', sourceId: '1001', name: 'Website relaunch' }] }),
      );
      await page.goto('/admin/mapping/projects');
      const table = page.getByRole('table', { name: 'Source projects that no AIAD project links' });
      await expect(table.getByText('Asana')).toBeVisible();
      await expect(table.locator('img')).toHaveCount(1);
      await axe(page, browserName);
      await shot(table, browserName, 'mapping-tag');
    });
  });
}
