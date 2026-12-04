import { test, expect, type Page } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { checkAxe, saveScreens } from '../support/screens';

type Spec = { type: string; title: string; query: { metric: string; dimensions: string[] }; layout: { w: number; h: number } };

// The seeded spec file is the single source of the widgets; the data is synthetic (ADR-008).
const overview = JSON.parse(
  readFileSync(new URL('../../../backend/src/aiad/dashboards/prebuilt/management_overview.json', import.meta.url), 'utf8'),
) as { title: string; widgets: Spec[] };

const SOURCES: Record<string, string> = { pipeline: 'hubspot', delivery_health: 'jira' };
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

const PEOPLE = ['Ada Example', 'Grace Sample', 'Linus Demo', 'Mary Test', 'Alan Mock', 'Edsger Fake'];
const TEAMS = ['Platform', 'Delivery', 'Data', 'Design'];
const resultFor = (w: (typeof widgets)[number]) => {
  const { metric, dimensions } = w.spec.query;
  const dim = dimensions[0];
  if (dim) {
    const names = dim === 'person' ? PEOPLE : TEAMS;
    if (metric === 'hours')
      return {
        columns: [{ name: dim }, { name: 'booked_hours' }, { name: 'billable_hours' }],
        rows: names.map((n, k) => [n, 160 - k * 18, 130 - k * 15]),
      };
    return { columns: [{ name: dim }, { name: 'billable_ratio' }], rows: names.map((n, k) => [n, 0.82 - k * 0.05]) };
  }
  if (metric === 'hours') return { columns: [{ name: 'booked_hours' }, { name: 'billable_hours' }], rows: [[1284, 1042]] };
  if (metric === 'billable_ratio') return { columns: [{ name: 'billable_ratio' }], rows: [[0.81]] };
  if (metric === 'pipeline') return { columns: [{ name: 'deals' }], rows: [[18]] };
  return {
    columns: [{ name: 'overdue_share' }, { name: 'sprint_completion' }, { name: 'open_bugs' }],
    rows: [[0.12, 0.74, 9]],
  };
};

async function mockApi(page: Page, sources: string[]) {
  const tenants = [{ id: 't1', name: 'Northwind Demo', roles: ['management'] }];
  await page.route('**/api/me', (route) =>
    route.fulfill({
      json: { userId: 'u1', name: 'Ada Lovelace', email: 'ada@example.test', activeTenant: tenants[0], roles: ['management'], tenants },
    }),
  );
  await page.route('**/api/auth/csrf', (route) => route.fulfill({ json: { token: 'test-token' } }));
  await page.route('**/api/freshness', (route) =>
    route.fulfill({
      json: sources.map((source) => ({ source, lastSuccessAt: '2026-12-04T10:00:00Z', status: 'ok', message: '' })),
    }),
  );
  await page.route('**/api/dashboards', (route) =>
    route.fulfill({ json: [{ id: 'd1', title: overview.title, kind: 'shared', editable: false, prebuilt: true }] }),
  );
  await page.route('**/api/dashboards/d1', (route) =>
    route.fulfill({ json: { id: 'd1', title: overview.title, kind: 'shared', editable: false, widgets } }),
  );
  await page.route('**/api/query', (route) =>
    route.fulfill({
      json: { results: widgets.map((w) => ({ widgetId: w.id, ...resultFor(w), filterNotes: [] })) },
    }),
  );
}

const card = (page: Page, name: string) => page.getByRole('article', { name, exact: true });

async function box(page: Page, name: string) {
  const b = await card(page, name).boundingBox();
  if (!b) throw new Error(`no box for ${name}`);
  return b;
}

test('[REQ-029] [REQ-076] Jira and HubSpot enabled: KPI row, 2/3 + 1/3 split, person row and the table', async ({
  page,
  browserName,
}) => {
  test.skip(browserName !== 'chromium', 'Chromium screenshots and axe only');
  await mockApi(page, ['moco', 'jira', 'hubspot']);
  await page.goto('/dashboards/overview');
  await expect(page.getByRole('heading', { level: 1, name: 'Management Overview' })).toBeVisible();
  for (const w of widgets) await expect(card(page, w.spec.title)).toBeVisible();
  await expect(page.getByText('Loading the widget data')).toHaveCount(0);
  const [hours, ratio, deals, team, teamRatio, person, personRatio, health] = await Promise.all(
    widgets.map((w) => box(page, w.spec.title)),
  );
  expect(Math.abs(hours.y - ratio.y)).toBeLessThan(2);
  expect(Math.abs(ratio.y - deals.y)).toBeLessThan(2);
  expect(team.y).toBeGreaterThan(hours.y + hours.height - 2);
  expect(Math.abs(team.y - teamRatio.y)).toBeLessThan(2);
  expect(Math.abs(team.width / teamRatio.width - 2)).toBeLessThan(0.15);
  expect(person.y).toBeGreaterThan(team.y + team.height - 2);
  expect(Math.abs(person.y - personRatio.y)).toBeLessThan(2);
  expect(Math.abs(person.width - personRatio.width)).toBeLessThan(2);
  expect(health.y).toBeGreaterThan(person.y + person.height - 2);
  expect(health.width).toBeGreaterThan(hours.width * 2.9);
  await checkAxe(page);
  await saveScreens(page, 'aiad-325-overview');
});

test('[REQ-029] [REQ-076] Jira not enabled: Delivery health is not in the page', async ({ page, browserName }) => {
  test.skip(browserName !== 'chromium', 'Chromium screenshots and axe only');
  await mockApi(page, ['moco', 'hubspot']);
  await page.goto('/dashboards/overview');
  await expect(card(page, 'Deals, all stages')).toBeVisible();
  await expect(card(page, 'Billable ratio per person')).toBeVisible();
  await expect(page.getByText('Delivery health')).toHaveCount(0);
  await expect(page.getByText('No data yet')).toHaveCount(0);
  await checkAxe(page);
  await saveScreens(page, 'aiad-325-overview-no-jira');
});

test('[REQ-029] [REQ-076] Jira and HubSpot not enabled: Delivery health and Deals are not in the page', async ({
  page,
  browserName,
}) => {
  test.skip(browserName !== 'chromium', 'Chromium screenshots and axe only');
  await mockApi(page, ['moco']);
  await page.goto('/dashboards/overview');
  await expect(card(page, 'Hours')).toBeVisible();
  await expect(card(page, 'Billable ratio')).toBeVisible();
  await expect(page.getByText('Delivery health')).toHaveCount(0);
  await expect(page.getByText('Deals, all stages')).toHaveCount(0);
  await expect(page.getByText('No data yet')).toHaveCount(0);
  const [hours, ratio] = [await box(page, 'Hours'), await box(page, 'Billable ratio')];
  expect(Math.abs(hours.width - ratio.width)).toBeLessThan(2);
  await checkAxe(page);
  await saveScreens(page, 'aiad-325-overview-no-jira-hubspot');
});
