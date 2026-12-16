import { test, expect, type Page, type Route } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { checkAxe, saveScreens } from '../support/screens';

type Spec = {
  type: string;
  title: string;
  query: { metric: string; dimensions: string[] };
  layout: { w: number; h: number };
};

// The seeded spec file is the single source of the widgets; the data is synthetic (ADR-008).
const overview = JSON.parse(
  readFileSync(
    new URL('../../../backend/src/aiad/dashboards/prebuilt/management_overview.json', import.meta.url),
    'utf8',
  ),
) as { title: string; widgets: Spec[] };

const SOURCES: Record<string, string> = {
  pipeline: 'hubspot',
  delivery_health: 'jira',
};
// Same packing as `aiad seed-dashboards`: left to right, wrapping at 12 columns.
let cx = 0;
let cy = 0;
let rowH = 0;
const widgets = overview.widgets.map((spec, i) => {
  if (cx + spec.layout.w > 12) [cx, cy, rowH] = [0, cy + rowH, 0];
  const placed = {
    id: `w${i}`,
    x: cx,
    y: cy,
    createdBy: 'system',
    sources: [SOURCES[spec.query.metric] ?? 'moco'],
    spec: { spec_version: 1, ...spec },
  };
  cx += spec.layout.w;
  rowH = Math.max(rowH, spec.layout.h);
  return placed;
});

const PEOPLE = [
  'Ada Example',
  'Grace Sample',
  'Linus Demo',
  'Mary Test',
  'Alan Mock',
  'Edsger Fake',
  'Barbara Placeholder',
  'Donald Specimen',
  'Margaret Dummy',
  'Dennis Pattern',
  'Katherine Template',
  'Tim Prototype',
];
const TEAMS = ['Platform', 'Delivery', 'Data', 'Design'];
const PROJECTS = ['Synthetic Project Alpha', 'Synthetic Project Beta', 'Synthetic Project Gamma'];
// People in no team: the API sends the row with a name and no ID.
const NO_TEAM = 'No team';
const idOf = (k: number) => `00000000-0000-4000-8000-${String(k + 1).padStart(12, '0')}`;
const resultFor = (w: (typeof widgets)[number]) => {
  const { metric, dimensions } = w.spec.query;
  const dim = dimensions[0];
  if (metric === 'hours' && dim) {
    // The API shape: the name in the first cell, the ID as the row key.
    const names = dim === 'person' ? PEOPLE : [...TEAMS, NO_TEAM];
    return {
      columns: [{ name: dim }, { name: 'hours' }],
      rows: names.map((n, k) => [n, 160 - k * 11]),
      rowKeys: names.map((n, k) => (n === NO_TEAM ? null : idOf(k))),
    };
  }
  if (metric === 'hours') return { columns: [{ name: 'hours' }], rows: [[1284]] };
  if (metric === 'pipeline') return { columns: [{ name: 'deals' }], rows: [[18]] };
  // Delivery health per project: the name in the first cell, the ID as the row key.
  return {
    columns: [{ name: 'project' }, { name: 'overdue_share' }, { name: 'sprint_completion' }, { name: 'open_bugs' }],
    rows: PROJECTS.map((n, k) => [n, 0.12 + k * 0.07, 0.74 - k * 0.09, 9 - k * 2]),
    rowKeys: PROJECTS.map((_, k) => idOf(k + 100)),
  };
};
const RECORDS = {
  columns: [
    { name: 'entry_date', type: 'date' },
    { name: 'person_name', type: 'string' },
    { name: 'team_names', type: 'string' },
    { name: 'project_name', type: 'string' },
    { name: 'hours', type: 'number' },
  ],
  rows: [
    ['2026-12-14', 'Ada Example', 'Platform', 'Synthetic Project Alpha', 6.5],
    ['2026-12-14', 'Grace Sample', 'Platform', 'Synthetic Project Beta', 8],
    ['2026-12-11', 'Ada Example', 'Platform', 'Synthetic Project Alpha', 7.25],
  ],
  truncated: false,
  rowLimit: 5000,
  filterNotes: [],
};

// Returns the bodies of the widget queries, in the order of the requests.
async function mockApi(page: Page, sources: string[]) {
  const bodies: { globalFilters?: Record<string, unknown> }[] = [];
  const tenants = [{ id: 't1', name: 'Northwind Demo', roles: ['management'] }];
  await page.route('**/api/me', (route) =>
    route.fulfill({
      json: {
        userId: 'u1',
        name: 'Ada Lovelace',
        email: 'ada@example.test',
        activeTenant: tenants[0],
        roles: ['management'],
        tenants,
      },
    }),
  );
  await page.route('**/api/auth/csrf', (route) => route.fulfill({ json: { token: 'test-token' } }));
  await page.route('**/api/clients**', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/freshness', (route) =>
    route.fulfill({
      json: sources.map((source) => ({
        source,
        lastSuccessAt: '2026-12-04T10:00:00Z',
        status: 'ok',
        message: '',
      })),
    }),
  );
  await page.route('**/api/dashboards', (route) =>
    route.fulfill({
      json: [
        {
          id: 'd1',
          title: overview.title,
          kind: 'shared',
          editable: false,
          prebuilt: true,
        },
      ],
    }),
  );
  await page.route('**/api/dashboards/d1', (route) =>
    route.fulfill({
      json: {
        id: 'd1',
        title: overview.title,
        kind: 'shared',
        editable: false,
        widgets,
      },
    }),
  );
  await page.route('**/api/query', (route) => {
    bodies.push(route.request().postDataJSON());
    return route.fulfill({
      json: {
        results: widgets.map((w) => ({
          widgetId: w.id,
          ...resultFor(w),
          filterNotes: [],
        })),
      },
    });
  });
  await page.route('**/api/query/drilldown', (route) => route.fulfill({ json: RECORDS }));
  return bodies;
}

const card = (page: Page, name: string) => page.getByRole('article', { name, exact: true });

async function box(page: Page, name: string) {
  const b = await card(page, name).boundingBox();
  if (!b) throw new Error(`no box for ${name}`);
  return b;
}

const near = (a: number, b: number, tolerance = 2) => expect(Math.abs(a - b)).toBeLessThan(tolerance);

// Rows of the page: KPI row, team chart, person chart (and the table row when present).
async function expectRows(page: Page, hidden: string[] = []) {
  const b = Object.fromEntries(
    await Promise.all(
      widgets
        .filter((w) => !hidden.includes(w.spec.title))
        .map(async (w) => [w.spec.title, await box(page, w.spec.title)] as const),
    ),
  );
  const hours = b['Hours'];
  const team = b['Hours per team'];
  const person = b['Hours per person'];
  // A KPI card is half of the content width with or without Deals.
  near(hours.x, team.x);
  expect(Math.abs(hours.width / team.width - 1 / 2)).toBeLessThan(0.04);
  if (!hidden.includes('Deals, all stages')) {
    const deals = b['Deals, all stages'];
    near(hours.y, deals.y);
    near(hours.width, deals.width);
    near(deals.x + deals.width, team.x + team.width);
  }
  // Each chart takes the full width, one below the other.
  expect(team.y).toBeGreaterThan(hours.y + hours.height - 2);
  expect(person.y).toBeGreaterThan(team.y + team.height - 2);
  near(team.x, person.x);
  near(team.width, person.width);
  return b;
}

test('[REQ-029] [REQ-076] Jira and HubSpot enabled: KPI row, a full-width chart per team and per person, and the table', async ({
  page,
  browserName,
}) => {
  test.skip(browserName !== 'chromium', 'Chromium screenshots and axe only');
  await mockApi(page, ['moco', 'jira', 'hubspot']);
  await page.goto('/dashboards/overview');
  await expect(page.getByRole('heading', { level: 1, name: 'Management Overview' })).toBeVisible();
  for (const w of widgets) await expect(card(page, w.spec.title)).toBeVisible();
  await expect(page.getByText('Loading the widget data')).toHaveCount(0);
  let b!: Awaited<ReturnType<typeof expectRows>>;
  // The grid animates its items for a moment after load; retry until the boxes settle.
  await expect(async () => {
    b = await expectRows(page);
  }).toPass();
  expect(b['Delivery health per project'].y).toBeGreaterThan(b['Hours per person'].y + b['Hours per person'].height - 2);
  near(b['Delivery health per project'].width, b['Hours per team'].width);
  // Total hours only: no billable hours and no ratio on the overview (Tech Lead, 2026-12-15).
  await expect(page.getByText(/billable/i)).toHaveCount(0);
  // One period control, and no client filter: hours are not logged per client.
  await expect(page.getByRole('group', { name: 'Period' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'All time' })).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByRole('combobox', { name: 'Clients' })).toHaveCount(0);
  await checkAxe(page);
  await saveScreens(page, 'aiad-325-overview');
});

test('[REQ-029] [REQ-076] Jira not enabled: Delivery health is not in the page and the rows keep their layout', async ({
  page,
  browserName,
}) => {
  test.skip(browserName !== 'chromium', 'Chromium screenshots and axe only');
  await mockApi(page, ['moco', 'hubspot']);
  await page.goto('/dashboards/overview');
  await expect(card(page, 'Hours per person')).toBeVisible();
  await expect(page.getByText('Delivery health per project')).toHaveCount(0);
  await expect(page.getByText('No data yet')).toHaveCount(0);
  await expect(() => expectRows(page, ['Delivery health per project'])).toPass();
  await checkAxe(page);
  await saveScreens(page, 'aiad-325-overview-no-jira');
});

test('[REQ-029] [REQ-076] Jira and HubSpot not enabled: Deals and Delivery health are not in the page', async ({
  page,
  browserName,
}) => {
  test.skip(browserName !== 'chromium', 'Chromium screenshots and axe only');
  await mockApi(page, ['moco']);
  await page.goto('/dashboards/overview');
  await expect(card(page, 'Hours per person')).toBeVisible();
  await expect(page.getByText('Delivery health per project')).toHaveCount(0);
  await expect(page.getByText('Deals, all stages')).toHaveCount(0);
  await expect(page.getByText('No data yet')).toHaveCount(0);
  await expect(() => expectRows(page, ['Deals, all stages', 'Delivery health per project'])).toPass();
  await checkAxe(page);
  await saveScreens(page, 'aiad-325-overview-no-jira-hubspot');
});

test('[REQ-029] the team chart takes the width of its card and shows every team by name', async ({
  page,
  browserName,
}) => {
  test.skip(browserName !== 'chromium', 'Chromium only');
  await mockApi(page, ['moco', 'jira', 'hubspot']);
  await page.goto('/dashboards/overview');
  const chart = card(page, 'Hours per team');
  await expect(chart).toBeVisible();
  const names = [...TEAMS, NO_TEAM];
  const visible = () =>
    chart.evaluate((el, expected) => {
      const edge = el.getBoundingClientRect().right;
      return expected.filter((n) =>
        Array.from(el.querySelectorAll('svg text')).some(
          (t) => t.textContent === n && t.getBoundingClientRect().right <= edge,
        ),
      ).length;
    }, names);
  await expect.poll(visible, { timeout: 2000 }).toBe(names.length);
  const share = () =>
    // The chart is the `img` of the card; the card title has a small icon that is an SVG too.
    chart.evaluate(
      (el) => (el.querySelector('[role="img"] svg')?.getBoundingClientRect().width ?? 0) / el.getBoundingClientRect().width,
    );
  await expect.poll(share, { timeout: 2000 }).toBeGreaterThan(0.9);
  // No ID shows in the chart.
  await expect(chart.getByText(/[0-9a-f]{8}-[0-9a-f]{4}-/)).toHaveCount(0);
});

test('[REQ-027] [REQ-028] a period applies with one click, and a team opens its records with names and no IDs', async ({
  page,
  browserName,
}) => {
  test.skip(browserName !== 'chromium', 'Chromium screenshots and axe only');
  const bodies = await mockApi(page, ['moco', 'jira', 'hubspot']);
  await page.goto('/dashboards/overview');
  await expect(card(page, 'Hours per team')).toBeVisible();
  await expect.poll(() => bodies.length).toBeGreaterThan(0);
  expect(bodies.at(-1)?.globalFilters).toEqual({});

  await page.getByRole('button', { name: 'This month' }).click();
  await expect
    .poll(() => bodies.at(-1)?.globalFilters)
    .toEqual({ dateFrom: expect.stringMatching(/^\d{4}-\d{2}-01$/), dateTo: expect.stringMatching(/^\d{4}-\d{2}-\d{2}$/) });
  await expect(page.getByRole('button', { name: 'This month' })).toHaveAttribute('aria-pressed', 'true');

  // The keyboard path to a bar: the value buttons of the chart. "No team" has no ID, so no records.
  await expect(page.getByRole('button', { name: `Show records for ${NO_TEAM}` })).toHaveCount(0);
  await page.getByRole('button', { name: 'Show records for Platform' }).focus();
  await page.keyboard.press('Enter');
  const panel = page.getByRole('dialog', { name: 'Records: Hours per team \u00b7 Platform' });
  await expect(panel).toBeVisible();
  await expect(panel.getByRole('columnheader')).toHaveText(['Date', 'Person', 'Team', 'Project', 'Hours']);
  await expect(panel.getByRole('cell', { name: '14 Dec 2026' }).first()).toBeVisible();
  await expect(panel.getByRole('cell', { name: 'Grace Sample' })).toBeVisible();
  await expect(panel.getByText(/[0-9a-f]{8}-[0-9a-f]{4}-/)).toHaveCount(0);
  await checkAxe(page);
  await saveScreens(page, 'aiad-325-overview-records');
});

for (const [name, handler] of [
  ['never answers', () => new Promise<void>(() => {})],
  ['fails with 500', (route: Route) => route.fulfill({ status: 500, json: { detail: 'boom' } })],
] as const) {
  test(`[REQ-029] while /api/freshness ${name}, Deals and Delivery health are not in the page`, async ({ page }) => {
    await mockApi(page, ['moco', 'jira', 'hubspot']);
    await page.route('**/api/freshness', handler as (route: Route) => unknown);
    await page.goto('/dashboards/overview');
    await expect(page.getByRole('heading', { level: 1, name: 'Management Overview' })).toBeVisible();
    await expect(page.getByRole('article', { name: 'Hours', exact: true })).toBeVisible();
    await expect(page.getByText('Deals, all stages')).toHaveCount(0);
    await expect(page.getByText('Delivery health per project')).toHaveCount(0);
    await expect(page.getByText('No data yet')).toHaveCount(0);
  });
}
