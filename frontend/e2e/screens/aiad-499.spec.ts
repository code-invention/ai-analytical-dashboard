import { test, expect, type Page } from '@playwright/test';
import { checkAxe } from '../support/screens';

// Step 3 of the connect dialog for Asana (AIAD-499): the workspace and the project choice.
// Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['admin'] };
const me = { userId: 'u1', name: 'Ada Lovelace', email: 'ada@example.test', roles: ['admin'], activeTenant: tenant, tenants: [tenant] };
const northwind = { id: '9001', name: 'Northwind Demo' };
const contoso = { id: '9002', name: 'Contoso Demo' };
const named = (names: string[], first = 1001) => names.map((name, i) => ({ id: String(first + i), name }));
const some = named(['Website relaunch', 'Brand guide', 'Onboarding', 'Customer survey']);

interface Mock {
  workspaces?: { id: string; name: string }[];
  projects?: Record<string, { id: string; name: string }[]>;
  filters?: object;
  failProjects?: boolean;
  // A source with a finished first import shows "Manage" instead of "Continue setup".
  imported?: boolean;
}

async function mock(page: Page, { workspaces = [northwind], projects = { '9001': some }, filters = {}, failProjects = false, imported = false }: Mock = {}) {
  let put: unknown;
  await page.route('**/api/me', (r) => r.fulfill({ json: me }));
  await page.route('**/api/freshness', (r) => r.fulfill({ json: [] }));
  await page.route('**/api/auth/csrf', (r) => r.fulfill({ json: { token: 'x' } }));
  await page.route('**/api/admin/prebuilt-dashboards', (r) => r.fulfill({ json: { state: 'none' } }));
  await page.route('**/api/admin/sync-runs**', (r) => r.fulfill({ json: [] }));
  await page.route('**/api/admin/connectors/*/reconcile/stopped', (r) => r.fulfill({ status: 404, json: {} }));
  await page.route('**/api/admin/connectors', (r) =>
    r.fulfill({
      json: [
        {
          source: 'asana',
          enabled: true,
          hasCredentials: true,
          accessKind: 'api_key',
          oauthAvailable: false,
          filters,
          paused: false,
          status: 'connected',
          lastSuccessAt: imported ? '2026-12-08T13:05:00Z' : null,
          lastRun: null,
          counts: {},
          firstImport: { state: imported ? 'succeeded' : 'none', runAfter: null, endedAt: imported ? '2026-12-08T13:05:00Z' : null, counts: {} },
        },
      ],
    }),
  );
  await page.route('**/api/admin/connectors/asana/workspaces', (r) => r.fulfill({ json: workspaces }));
  await page.route('**/api/admin/connectors/asana/projects?**', (r) => {
    const workspace = new URL(r.request().url()).searchParams.get('workspace') ?? '';
    return failProjects
      ? r.fulfill({ status: 502, json: { title: 'Bad gateway', status: 502, detail: 'Asana cannot be read.' } })
      : r.fulfill({ json: projects[workspace] ?? [] });
  });
  await page.route('**/api/admin/connectors/asana', (r) => {
    put = r.request().postDataJSON();
    return r.fulfill({ json: { reconcileQueued: false } });
  });
  await page.route('**/api/admin/connectors/first-import-window', (r) =>
    r.fulfill({ json: { insideBusinessHours: false, startsAt: '2026-12-08T20:00:00+01:00' } }),
  );
  return { put: () => put };
}

// Presses Tab until the control has the focus; the keyboard is the only input from here on.
async function tabTo(page: Page, name: string, role: 'button' | 'checkbox' | 'combobox' | 'searchbox' = 'button') {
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

    const shot = async (page: Page, browserName: string, name: string) => {
      if (process.env.UPDATE_SCREENS !== '1' || browserName !== 'chromium') return;
      await page.getByRole('dialog').screenshot({ path: `../docs/design/screens/aiad-499/${name}-${label}.png` });
    };
    const axe = async (page: Page, browserName: string) => {
      if (browserName === 'chromium') await checkAxe(page);
    };
    const openStep3 = async (page: Page) => {
      await page.goto('/admin/data-sources');
      await page.getByRole('button', { name: 'Continue setup of Asana' }).click();
      await expect(page.getByRole('heading', { level: 2, name: 'Connect Asana: Choose what to sync' })).toBeFocused();
    };

    test(`[REQ-098] [REQ-091] [REQ-076] one workspace: the name, the projects, the choice and the save by keyboard at ${label}`, async ({ page, browserName }) => {
      const api = await mock(page);
      await openStep3(page);
      const dialog = page.getByRole('dialog');
      await expect(dialog.getByText('Northwind Demo')).toBeVisible();
      await expect(dialog.getByRole('group', { name: 'Asana projects' })).toBeVisible();
      await axe(page, browserName);
      await shot(page, browserName, 'one-workspace');
      await tabTo(page, 'Brand guide', 'checkbox');
      await page.keyboard.press('Space');
      await tabTo(page, 'Select all', 'checkbox');
      await expect(dialog.getByRole('checkbox', { name: 'Select all' })).toBeVisible();
      await tabTo(page, 'Next');
      await page.keyboard.press('Enter');
      await expect(page.getByRole('heading', { level: 2, name: 'Connect Asana: First import' })).toBeFocused();
      expect(api.put()).toEqual({ enabled: true, workspaceGid: '9001', projects: ['1002'] });
    });

    test(`[REQ-098] two workspaces: select a workspace first, "Next" without a project shows a message at ${label}`, async ({ page, browserName }) => {
      await mock(page, { workspaces: [northwind, contoso], projects: { '9001': some, '9002': named(['Audit 2027'], 2001) } });
      await openStep3(page);
      const dialog = page.getByRole('dialog');
      await expect(dialog.getByRole('combobox', { name: 'Workspace' })).toHaveValue('');
      await axe(page, browserName);
      await shot(page, browserName, 'two-workspaces');
      await dialog.getByRole('button', { name: 'Next' }).click();
      await expect(dialog.getByRole('alert').filter({ hasText: 'Select a workspace.' })).toBeVisible();
      await shot(page, browserName, 'workspace-required');
      await dialog.getByRole('combobox', { name: 'Workspace' }).selectOption({ label: 'Contoso Demo' });
      await expect(dialog.getByRole('checkbox', { name: 'Audit 2027' })).toBeVisible();
      await dialog.getByRole('button', { name: 'Next' }).click();
      await expect(dialog.getByRole('alert').filter({ hasText: 'Select at least one project.' })).toBeVisible();
      await expect(page.getByRole('heading', { level: 2, name: 'Connect Asana: Choose what to sync' })).toBeVisible();
      await axe(page, browserName);
      await shot(page, browserName, 'project-required');
    });

    test(`[REQ-091] [REQ-076] more than 10 projects: the search and "Select all" at ${label}`, async ({ page, browserName }) => {
      const many = named(Array.from({ length: 14 }, (_, i) => (i < 3 ? `Alpha ${i + 1}` : `Project ${i + 1}`)));
      const api = await mock(page, { projects: { '9001': many } });
      await openStep3(page);
      const dialog = page.getByRole('dialog');
      await tabTo(page, 'Search by name', 'searchbox');
      await page.keyboard.type('alpha');
      await expect(dialog.getByText('3 of 14 projects')).toBeVisible();
      await tabTo(page, 'Select all', 'checkbox');
      await page.keyboard.press('Space');
      await axe(page, browserName);
      await shot(page, browserName, 'search-select-all');
      await dialog.getByRole('button', { name: 'Next' }).click();
      await expect(page.getByRole('heading', { level: 2, name: 'Connect Asana: First import' })).toBeFocused();
      expect(api.put()).toEqual({ enabled: true, workspaceGid: '9001', projects: ['1001', '1002', '1003'] });
    });

    test(`[REQ-098] an empty workspace says so at ${label}`, async ({ page, browserName }) => {
      await mock(page, { projects: { '9001': [] } });
      await openStep3(page);
      const dialog = page.getByRole('dialog');
      await expect(dialog.getByText('AIAD found no project in this workspace.')).toBeVisible();
      await expect(dialog.getByRole('button', { name: 'Refresh' })).toBeVisible();
      await axe(page, browserName);
      await shot(page, browserName, 'empty-workspace');
    });

    test(`[REQ-098] a failed project list shows "Try again" at ${label}`, async ({ page, browserName }) => {
      await mock(page, { failProjects: true });
      await openStep3(page);
      const dialog = page.getByRole('dialog');
      await expect(dialog.getByText('AIAD could not read the projects from Asana. Try again.')).toBeVisible();
      await expect(dialog.getByRole('button', { name: 'Try again' })).toBeVisible();
      await axe(page, browserName);
      await shot(page, browserName, 'list-failed');
    });

    test(`[REQ-091] [REQ-076] removing a saved project shows the confirm step before the save at ${label}`, async ({ page, browserName }) => {
      const api = await mock(page, { filters: { workspaceGid: '9001', projects: ['1001', '1002'] }, imported: true });
      await page.goto('/admin/data-sources');
      await page.getByRole('button', { name: 'Manage Asana' }).click();
      await page.getByRole('button', { name: 'Change what to sync' }).click();
      const dialog = page.getByRole('dialog');
      await expect(dialog.getByRole('checkbox', { name: 'Website relaunch' })).toBeChecked();
      await dialog.getByRole('checkbox', { name: 'Brand guide' }).uncheck();
      await dialog.getByRole('button', { name: 'Next' }).click();
      await expect(dialog.getByText('AIAD removes the projects Brand guide and their tasks at the next reconciliation.')).toBeVisible();
      await expect(dialog.getByRole('button', { name: 'Keep editing' })).toBeFocused();
      expect(api.put()).toBeUndefined();
      await axe(page, browserName);
      await shot(page, browserName, 'confirm-removal');
      await tabTo(page, 'Save and remove');
      await page.keyboard.press('Enter');
      await expect(page.getByRole('heading', { level: 2, name: 'Connect Asana: First import' })).toBeFocused();
      expect(api.put()).toEqual({ enabled: true, workspaceGid: '9001', projects: ['1001'], confirmRemoval: true });
    });
  });
}
