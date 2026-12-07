import { test, expect, type Page } from '@playwright/test';
import { readFileSync } from 'node:fs';

// The seeded spec file is the single source of the widgets.
const capacity = JSON.parse(
  readFileSync(new URL('../../backend/src/aiad/dashboards/prebuilt/capacity_delivery.json', import.meta.url), 'utf8'),
) as { title: string; widgets: { spec_version: number; type: string; title: string; query: { metric: string; dimensions: string[] }; layout: object }[] };

const tenants = [{ id: 't1', name: 'Tenant One', roles: ['management'] }];
const health = (metric: string) => metric === 'delivery_health';
const widgets = capacity.widgets.map((spec, i) => ({
  id: `w${i}`,
  x: 0,
  y: i,
  createdBy: 'user',
  spec,
  sources: [health(spec.query.metric) ? 'jira' : 'moco'],
}));
const values = (metric: string) => (health(metric) ? [0.2, 0.5, 3] : metric === 'hours' ? [10, 8] : [0.8]);
const projects = ['Synthetic Project Alpha', 'Synthetic Project Beta', 'Synthetic Project Gamma'];
const labels = (metric: string) => (health(metric) ? projects : ['Synthetic A', 'Synthetic B']);
const names = (metric: string) =>
  health(metric) ? ['overdue_share', 'sprint_completion', 'open_bugs'] : metric === 'hours' ? ['booked_hours', 'billable_hours'] : ['billable_ratio'];

async function open(page: Page, connectors: string[]) {
  await page.route('**/api/me', (route) =>
    route.fulfill({ json: { userId: 'u1', activeTenant: tenants[0], roles: ['management'], tenants } }),
  );
  await page.route('**/api/auth/csrf', (route) => route.fulfill({ json: { token: 'test-token' } }));
  await page.route('**/api/freshness', (route) =>
    route.fulfill({
      json: connectors.map((source) => ({ source, lastSuccessAt: '2026-12-04T10:00:00Z', status: 'ok', message: '' })),
    }),
  );
  await page.route('**/api/dashboards', (route) =>
    route.fulfill({ json: [{ id: 'd1', title: capacity.title, kind: 'shared', editable: false, prebuilt: true }] }),
  );
  await page.route('**/api/dashboards/d1', (route) =>
    route.fulfill({ json: { id: 'd1', title: capacity.title, kind: 'shared', editable: false, widgets } }),
  );
  await page.route('**/api/query', (route) =>
    route.fulfill({
      json: {
        results: widgets.map((w) => ({
          widgetId: w.id,
          columns: [...w.spec.query.dimensions.map((d) => ({ name: d })), ...names(w.spec.query.metric).map((name) => ({ name }))],
          rows: w.spec.query.dimensions.length
            ? labels(w.spec.query.metric).map((label) => [label, ...values(w.spec.query.metric)])
            : [values(w.spec.query.metric)],
          filterNotes: [],
        })),
      },
    }),
  );
  await page.goto('/dashboards/capacity');
  await expect(page.getByRole('heading', { level: 1, name: 'Capacity and Delivery' })).toBeVisible();
}

test('[REQ-031] the dashboard renders the widgets per person, team and project', async ({ page }) => {
  await open(page, ['moco', 'jira']);
  for (const w of widgets) await expect(page.getByRole('article', { name: w.spec.title, exact: true })).toBeVisible();
  await expect(page.getByText('Loading the widget data')).toHaveCount(0);
  const table = page.getByRole('article', { name: 'Delivery health per project', exact: true });
  for (const project of projects) await expect(table.getByText(project)).toBeVisible();
  await expect(table.getByRole('row')).toHaveCount(projects.length + 1);
  await expect(page.getByText(/utilization/i)).toHaveCount(0);
  await expect(page.getByText('View only')).toBeVisible();
});

test('[REQ-031] without a jira entry in the freshness call the delivery health widget is hidden, with no "No data yet"', async ({
  page,
}) => {
  await open(page, ['moco']);
  await expect(page.getByRole('article', { name: 'Hours per person', exact: true })).toBeVisible();
  await expect(page.getByRole('article', { name: 'Delivery health per project' })).toHaveCount(0);
  await expect(page.getByText('No data yet')).toHaveCount(0);
});
