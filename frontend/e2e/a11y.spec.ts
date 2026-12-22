import { test, expect, type Page } from '@playwright/test';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { checkAxe } from './support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const none = { status: 'no_linked_record' };
const longText = 'The synthetic portal gives staff one place for requests and status. '.repeat(20).trim();
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['management'] };

// The preview of a change set of the AI chat: one widget that stays, one new widget and one that Apply removes.
const PROPOSAL = '33333333-3333-4333-8333-333333333333';
const SESSION = '22222222-2222-4222-8222-222222222222';
const kpi = (title: string) => ({ spec_version: 1, type: 'kpi', title, query: { metric: 'hours' }, layout: { w: 4, h: 2 } });
const preview = {
  id: PROPOSAL,
  sessionId: SESSION,
  status: 'pending',
  hash: 'a'.repeat(64),
  dashboardId: 'd1',
  dashboardTitle: 'Team Hours',
  isNewDashboard: false,
  steps: [
    { op: 'add', spec: kpi('Hours booked') },
    { op: 'remove', widget_id: 'w4' },
  ],
  current: {},
  widgets: [
    { id: 'w1', spec: kpi('Hours this year'), sources: ['moco'], x: 0, y: 0, mark: 'unchanged' },
    { id: null, spec: kpi('Hours booked'), sources: ['moco'], x: 4, y: 0, mark: 'new' },
  ],
  removed: [{ id: 'w4', spec: kpi('Old absences') }],
};

// One entry per route in src/routes: the pattern as declared, an example URL and the h1 of the loaded page.
// The guard below fails when a route file has a pattern that is not listed here.
const ROUTES = [
  { pattern: '/', path: '/', h1: 'Welcome, Ada' },
  { pattern: '/metrics', path: '/metrics', h1: 'Metrics' },
  { pattern: '/chat', path: '/chat', h1: 'Ask AIAD' },
  { pattern: '/dashboards', path: '/dashboards', h1: 'Dashboards' },
  { pattern: '/dashboards/overview', path: '/dashboards/overview', h1: 'Management Overview' },
  { pattern: '/dashboards/$id', path: '/dashboards/d1', h1: 'Team Hours' },
  { pattern: '/dashboards/preview/$proposalId', path: `/dashboards/preview/${PROPOSAL}?sessionId=${SESSION}`, h1: 'Team Hours' },
  { pattern: '/clients', path: '/clients', h1: 'Clients' },
  { pattern: '/clients/$id', path: '/clients/c1', h1: 'Fabrikam Demo GmbH' },
  { pattern: '/settings/risk', path: '/settings/risk', h1: 'Risk thresholds' },
  { pattern: '/admin/mapping/clients', path: '/admin/mapping/clients', h1: 'Map clients', admin: true },
  { pattern: '/admin/mapping/projects', path: '/admin/mapping/projects', h1: 'Map projects', admin: true },
  { pattern: '/admin/mapping/people', path: '/admin/mapping/people', h1: 'Map people', admin: true },
  { pattern: '/admin/data-sources', path: '/admin/data-sources', h1: 'Data sources', admin: true },
  { pattern: '/admin/data-sources/$source/review-clients', path: '/admin/data-sources/teamos/review-clients', h1: 'Review clients', admin: true },
  { pattern: '/no-access', path: '/no-access', h1: 'No access', signedInWithoutGroup: true },
];

async function mockApi(page: Page) {
  await page.route('**/api/me', (route) =>
    route.fulfill({
      json: {
        userId: 'u1',
        name: 'Ada Lovelace',
        email: 'ada@example.test',
        activeTenant: tenant,
        roles: ['management'],
        tenants: [tenant],
      },
    }),
  );
  await page.route('**/api/auth/csrf', (route) => route.fulfill({ json: { token: 'csrf' } }));
  await page.route('**/api/settings/risk-thresholds', (route) =>
    route.fulfill({ json: { overdueSharePercent: 20, sprintCompletionPercent: 70 } }),
  );
  await page.route('**/api/projects/at-risk', (route) =>
    route.fulfill({
      json: {
        projects: [
          {
            projectId: 'p1',
            projectName: 'Portal Demo',
            rules: [
              { rule: 'overdue_issues', text: 'More than 20% of the open issues are overdue (30%: 3 of 10).', measuredPercent: 30, thresholdPercent: 20 },
            ],
          },
        ],
      },
    }),
  );
  await page.route('**/api/freshness', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/metrics', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/chat/sessions', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/clients**', (route) =>
    route.fulfill({
      json: route.request().url().includes('/360')
        ? {
            clientId: 'c1',
            name: 'Fabrikam Demo GmbH',
            links: [],
            hours: none,
            deals: none,
            delivery: none,
            teamos: {
              status: 'ok',
              projects: [
                {
                  projectId: 'p1',
                  name: 'Portal',
                  status: 'Active',
                  url: 'https://www.notion.so/example-portal',
                  lastEditedAt: '2026-11-20T10:00:00Z',
                  startDate: '2026-03-01',
                  links: { prd: 'https://example.com/prd', figma: 'https://example.com/figma' },
                  overview: longText,
                  successCriteria: longText,
                  businessValue: 'Fewer manual steps for the demo team.',
                  team: [
                    { role: 'Lead', name: 'Alex Example', responsibilities: 'Delivery and planning' },
                    { role: 'Client sponsor', name: 'Pat Example', responsibilities: null },
                  ],
                },
                {
                  projectId: 'p2',
                  name: 'Mobile App',
                  status: 'Planned',
                  url: 'https://www.notion.so/example-mobile',
                  lastEditedAt: null,
                  startDate: null,
                  links: {},
                },
              ],
            },
          }
        : [{ id: 'c1', name: 'Fabrikam Demo GmbH' }],
    }),
  );
  await page.route('**/api/dashboards', (route) =>
    route.fulfill({
      json: [
        {
          id: 'd1',
          title: 'Team Hours',
          kind: 'shared',
          editable: false,
          prebuilt: false,
        },
        { id: 'd3', title: 'Management Overview', kind: 'shared', editable: false, prebuilt: true },
      ],
    }),
  );
  await page.route('**/api/dashboards/d1', (route) =>
    route.fulfill({
      json: {
        id: 'd1',
        title: 'Team Hours',
        kind: 'shared',
        editable: false,
        widgets: [],
      },
    }),
  );
  for (const [id, title] of [['d3', 'Management Overview']]) {
    await page.route(`**/api/dashboards/${id}`, (route) =>
      route.fulfill({ json: { id, title, kind: 'shared', editable: false, widgets: [] } }),
    );
  }
  await page.route(`**/api/approvals/${PROPOSAL}/preview**`, (route) => route.fulfill({ json: preview }));
  // Only the preview page has widgets here: each one gets a number, so axe scans loaded widgets.
  await page.route('**/api/query', (route) => {
    const asked = (route.request().postDataJSON() as { items?: { widgetId: string }[] } | null)?.items ?? [];
    const items = page.url().includes('/dashboards/preview/') ? asked : [];
    return route.fulfill({
      json: {
        results: items.map((item) => ({
          widgetId: item.widgetId,
          columns: [{ name: 'hours', type: 'number' }],
          rows: [[42]],
          filterNotes: [],
        })),
      },
    });
  });
}

async function mockRegistry(page: Page) {
  const clients = [
    { id: 'c1', name: 'Fabrikam Demo GmbH', links: [{ source: 'hubspot', sourceId: 'h1', name: 'Fabrikam Demo' }] },
  ];
  const unlinked = [
    { source: 'hubspot', sourceId: 'h2', name: 'Adventure Demo Ltd' },
    { source: 'notion', sourceId: 'n1', name: 'Tailspin Demo' },
  ];
  await page.route('**/api/admin/registry/clients/unlinked-records', (route) => route.fulfill({ json: unlinked }));
  await page.route('**/api/admin/registry/clients/c1', (route) => route.fulfill({ status: 204 }));
  await page.route('**/api/admin/registry/projects/unlinked-records', (route) =>
    route.fulfill({ json: [{ source: 'moco', sourceId: 'm1', name: 'Intranet Demo' }] }),
  );
  await page.route('**/api/admin/registry/projects', (route) =>
    route.fulfill({ json: [{ id: 'p1', name: 'Portal Demo', clientId: null, links: [{ source: 'jira', sourceId: 'j1', name: 'PORTAL' }] }] }),
  );
  await page.route('**/api/admin/people/unmatched', (route) =>
    route.fulfill({ json: [{ id: 'q1', name: 'Grace Example', email: 'grace@example.test', sources: ['jira'] }] }),
  );
  await page.route('**/api/admin/registry/clients', (route) =>
    route.request().method() === 'POST' ? route.fulfill({ status: 201, json: {} }) : route.fulfill({ json: clients }),
  );
}

function routePaths(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const file = join(dir, name);
    if (statSync(file).isDirectory()) return routePaths(file);
    if (!/\.tsx?$/.test(name) || name.includes('.test.')) return [];
    return [...readFileSync(file, 'utf8').matchAll(/^\s*path: '([^']+)'/gm)].map((m) => m[1]);
  });
}

test('[REQ-076] the route list covers every route in src/routes', () => {
  expect(routePaths(fileURLToPath(new URL('../src/routes', import.meta.url))).sort()).toEqual(
    ROUTES.map((r) => r.pattern).sort(),
  );
});

for (const { path, h1, ...rest } of ROUTES) {
  test(`[REQ-076] [REQ-083] ${path} has no serious or critical axe violation and no untranslated key`, async ({
    page,
    browserName,
  }) => {
    await mockApi(page);
    // A user in no group gets the no-access page; a user with a role is redirected away from it.
    if ('admin' in rest) {
      const me = { userId: 'u1', activeTenant: tenant, roles: ['admin'], tenants: [tenant] };
      await mockRegistry(page);
      await page.route('**/api/me', (route) => route.fulfill({ json: me }));
      await page.route('**/api/admin/link-suggestions', (route) => route.fulfill({ json: [] }));
      await page.route('**/api/admin/connectors', (route) => route.fulfill({ json: [] }));
      await page.route('**/api/admin/prebuilt-dashboards', (route) => route.fulfill({ json: { state: 'none' } }));
      await page.route('**/api/admin/teamos/excluded-pages', (route) => route.fulfill({ json: [] }));
      await page.route('**/api/admin/registry/clients/review**', (route) => route.fulfill({ json: { records: [] } }));
    }
    if ('signedInWithoutGroup' in rest)
      await page.route('**/api/me', (route) => route.fulfill({ json: { access: 'none' } }));
    await page.goto(path);
    await expect(page.getByRole('main')).toBeVisible();
    await expect(page.getByRole('heading', { level: 1, name: h1, exact: true })).toBeVisible();
    // Ready state: no skeleton and no loading text, so axe never scans a loading screen.
    await expect(page.locator('[aria-busy="true"]')).toHaveCount(0);
    await expect(page.getByText(/^Loading/)).toHaveCount(0);
    await expect(page.locator('html')).toHaveAttribute('lang', 'en');
    // REQ-083: the interface is English only, so a dotted key (for example "chat.empty.title" or "strings.navOverview") is a missing translation.
    const text = await page.locator('body').innerText();
    expect(text.match(/(?<![@\w.])[a-z][a-zA-Z0-9]*(?:\.[a-z][a-zA-Z0-9]*){2,}(?![@\w])/g) ?? []).toEqual([]);
    // Axe crashes the Firefox page on several screens (root cause: AIAD-295). Axe scans in Chromium only; the end-to-end tests run in Chromium and Firefox (AIAD-416).
    if (browserName !== 'firefox') await checkAxe(page);
  });
}

test('[REQ-030] [REQ-076] the project links of Client 360 are reachable with the keyboard', async ({ page }) => {
  await mockApi(page);
  await page.goto('/clients/c1');
  const section = page.getByRole('region', { name: 'Projects', exact: true });
  const first = section.getByRole('link', { name: 'Open in Notion: Portal (new tab)' });
  const second = section.getByRole('link', { name: 'Open in Notion: Mobile App (new tab)' });
  await expect(first).toBeVisible();
  // Start at the top of the page and Tab: the Notion button of the first project, then its links in page order.
  await page.locator('body').click({ position: { x: 0, y: 0 } });
  for (let i = 0; i < 80 && !(await first.evaluate((el) => el === document.activeElement)); i++) {
    await page.keyboard.press('Tab');
  }
  await expect(first).toBeFocused();
  for (const label of ['PRD', 'Figma']) {
    await page.keyboard.press('Tab');
    await expect(section.getByRole('link', { name: `Open ${label} of Portal (new tab)` })).toBeFocused();
  }
  // The two long sections of Portal add a "Show more" button each; the short one adds none.
  for (const name of ['Overview', 'Success criteria']) {
    await page.keyboard.press('Tab');
    await expect(section.getByRole('button', { name: `Show more of ${name} of Portal` })).toBeFocused();
  }
  // The team table scrolls on its own, so its region takes one Tab stop.
  await page.keyboard.press('Tab');
  await expect(section.getByRole('region', { name: 'Team of Portal' })).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(second).toBeFocused();
});

test('[REQ-017] [REQ-076] the Create client buttons of the clients screen work with the keyboard', async ({ page }) => {
  await mockApi(page);
  const me = { userId: 'u1', activeTenant: tenant, roles: ['admin'], tenants: [tenant] };
  await page.route('**/api/me', (route) => route.fulfill({ json: me }));
  await page.route('**/api/admin/link-suggestions', (route) => route.fulfill({ json: [] }));
  await mockRegistry(page);
  await page.goto('/admin/mapping/clients');
  const first = page.getByRole('button', { name: 'Create client from Adventure Demo Ltd' });
  const second = page.getByRole('button', { name: 'Create client from Tailspin Demo' });
  await first.focus();
  await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'Link to a client for Adventure Demo Ltd' })).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(second).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('group', { name: 'Notifications' }).filter({ hasText: 'Client Tailspin Demo is created and linked.' })).toBeVisible();
});

async function openClientMapping(page: Page) {
  await mockApi(page);
  const me = { userId: 'u1', activeTenant: tenant, roles: ['admin'], tenants: [tenant] };
  await page.route('**/api/me', (route) => route.fulfill({ json: me }));
  await page.route('**/api/admin/link-suggestions', (route) => route.fulfill({ json: [] }));
  await mockRegistry(page);
  await page.goto('/admin/mapping/clients');
}

test('[REQ-076] the rename and delete dialogs of the clients screen have no serious or critical axe violation', async ({
  page,
  browserName,
}) => {
  test.skip(browserName === 'firefox', 'Axe scans in Chromium only (AIAD-295).');
  await openClientMapping(page);
  for (const open of ['Rename Fabrikam Demo GmbH', 'Delete Fabrikam Demo GmbH']) {
    await page.getByRole('button', { name: open }).click();
    await expect(page.getByRole('dialog')).toBeVisible();
    await checkAxe(page);
    await page.getByRole('button', { name: 'Cancel' }).click();
    await expect(page.getByRole('dialog')).toBeHidden();
  }
  // The field error state too.
  await page.getByRole('button', { name: 'Rename Fabrikam Demo GmbH' }).click();
  await page.getByLabel('Client name').fill('');
  await page.getByRole('button', { name: 'Save name' }).click();
  await expect(page.getByText('Enter a name.')).toBeVisible();
  await checkAxe(page);
});

test('[REQ-017] [REQ-076] a keyboard-only walk renames and deletes a client and keeps the focus', async ({ page }) => {
  await openClientMapping(page);
  let clients = [{ id: 'c1', name: 'Fabrikam Demo GmbH', links: [] as unknown[] }];
  await page.route('**/api/admin/registry/clients', (route) => route.fulfill({ json: clients }));
  await page.route('**/api/admin/registry/clients/c1', (route) => {
    if (route.request().method() === 'PATCH') {
      clients = [{ ...clients[0], name: (route.request().postDataJSON() as { name: string }).name }];
    } else {
      clients = [];
    }
    return route.fulfill({ status: 204 });
  });
  await page.reload();
  const rename = page.getByRole('button', { name: 'Rename Fabrikam Demo GmbH' });
  await rename.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('dialog')).toBeVisible();
  // Escape closes the dialog and the focus goes back to the trigger.
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog')).toBeHidden();
  await expect(rename).toBeFocused();
  await page.keyboard.press('Enter');
  const field = page.getByLabel('Client name');
  for (let i = 0; i < 5 && !(await field.evaluate((el) => el === document.activeElement)); i++) {
    await page.keyboard.press('Tab');
  }
  await expect(field).toBeFocused();
  await page.keyboard.press('Control+A');
  await page.keyboard.type('Fabrikam Demo AG');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('group', { name: 'Notifications' }).filter({ hasText: 'The client is renamed to Fabrikam Demo AG.' })).toBeVisible();
  const renamed = page.getByRole('button', { name: 'Rename Fabrikam Demo AG' });
  await expect(renamed).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'Delete Fabrikam Demo AG' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('dialog')).toContainText('Its source records show as unlinked again');
  const confirm = page.getByRole('dialog').getByRole('button', { name: 'Delete', exact: true });
  for (let i = 0; i < 5 && !(await confirm.evaluate((el) => el === document.activeElement)); i++) {
    await page.keyboard.press('Tab');
  }
  await expect(confirm).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByText('No AIAD clients yet')).toBeVisible();
  await expect(page.getByRole('heading', { level: 2, name: 'AIAD clients' })).toBeFocused();
});

test('[REQ-076] the link dialog of the clients screen has no serious or critical axe violation', async ({
  page,
  browserName,
}) => {
  test.skip(browserName === 'firefox', 'Axe scans in Chromium only (AIAD-295).');
  await openClientMapping(page);
  await page.getByRole('button', { name: 'Link to a client for Tailspin Demo' }).click();
  await expect(page.getByRole('dialog')).toBeVisible();
  await checkAxe(page);
  // The field error state too.
  await page.getByRole('button', { name: 'Link', exact: true }).click();
  await expect(page.getByText('Choose a client.')).toBeVisible();
  await checkAxe(page);
});

test('[REQ-017] [REQ-076] a keyboard-only walk links a record to a client and keeps the focus', async ({ page }) => {
  await openClientMapping(page);
  let linked = false;
  await page.route('**/api/admin/registry/clients/c1/links', (route) => {
    linked = true;
    return route.fulfill({ status: 201, json: {} });
  });
  await page.route('**/api/admin/registry/clients/unlinked-records', (route) =>
    route.fulfill({ json: linked ? [] : [{ source: 'notion', sourceId: 'n1', name: 'Tailspin Demo' }] }),
  );
  await page.reload();
  const trigger = page.getByRole('button', { name: 'Link to a client for Tailspin Demo' });
  await trigger.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('dialog')).toBeVisible();
  // Escape closes the dialog and the focus goes back to the trigger.
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog')).toBeHidden();
  await expect(trigger).toBeFocused();
  await page.keyboard.press('Enter');
  const field = page.getByRole('dialog').getByLabel('AIAD client');
  for (let i = 0; i < 5 && !(await field.evaluate((el) => el === document.activeElement)); i++) {
    await page.keyboard.press('Tab');
  }
  await expect(field).toBeFocused();
  await page.keyboard.press('ArrowDown');
  await page.keyboard.press('Tab');
  await page.keyboard.press('Tab');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('group', { name: 'Notifications' }).filter({ hasText: 'Tailspin Demo is linked to Fabrikam Demo GmbH.' })).toBeVisible();
  await expect(page.getByRole('heading', { level: 2, name: 'Unlinked source records' })).toBeFocused();
});
