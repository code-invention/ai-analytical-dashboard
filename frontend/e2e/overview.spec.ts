import { test, expect } from '@playwright/test';
import { readFileSync } from 'node:fs';

// The seeded spec file is the single source of the widgets.
const overview = JSON.parse(
  readFileSync(new URL('../../backend/src/aiad/dashboards/prebuilt/management_overview.json', import.meta.url), 'utf8'),
) as { title: string; widgets: { spec_version: number; type: string; title: string; query: { metric: string; dimensions: string[] }; layout: object }[] };

const tenants = [{ id: 't1', name: 'Tenant One', roles: ['management'] }];
const DEFERRED = /revenue|margin|utilization|budget|unbilled/i;
const widgets = overview.widgets.map((spec, i) => ({ id: `w${i}`, x: 0, y: i, createdBy: 'user', spec }));

// Synthetic rows for one widget: grouped widgets get two people or teams, others one row.
const KEYS = ['00000000-0000-0000-0000-000000000001', '00000000-0000-0000-0000-000000000002'];
const rowsFor = (spec: (typeof widgets)[number]['spec']) => {
  const width = spec.query.metric === 'delivery_health' ? 3 : 1;
  const values = Array.from({ length: width }, (_, n) => 10 + n);
  // A grouped row shows the name; its ID travels as the row key.
  return spec.query.dimensions.length ? KEYS.map((_, k) => [`Synthetic ${k + 1}`, ...values]) : [values];
};
const columnsFor = (spec: (typeof widgets)[number]['spec']) => {
  const names =
    spec.query.metric === 'delivery_health'
      ? ['overdue_share', 'sprint_completion', 'open_bugs']
      : [spec.query.metric === 'pipeline' ? 'deals' : 'hours'];
  return [...spec.query.dimensions.map((d) => ({ name: d })), ...names.map((name) => ({ name }))];
};

test('[REQ-029] [REQ-071] the Management Overview renders every in-scope KPI from one query and records the load time', async ({
  page,
}) => {
  let queries = 0;
  await page.route('**/api/me', (route) =>
    route.fulfill({ json: { userId: 'u1', activeTenant: tenants[0], roles: ['management'], tenants } }),
  );
  await page.route('**/api/auth/csrf', (route) => route.fulfill({ json: { token: 'test-token' } }));
  await page.route('**/api/freshness', (route) =>
    route.fulfill({
      json: ['moco', 'jira', 'hubspot'].map((source) => ({ source, lastSuccessAt: '2026-12-04T10:00:00Z', status: 'ok', message: '' })),
    }),
  );
  await page.route('**/api/dashboards', (route) =>
    route.fulfill({ json: [{ id: 'd1', title: overview.title, kind: 'shared', editable: false, prebuilt: true }] }),
  );
  await page.route('**/api/dashboards/d1', (route) =>
    route.fulfill({ json: { id: 'd1', title: overview.title, kind: 'shared', editable: false, widgets } }),
  );
  await page.route('**/api/query', (route) => {
    queries += 1;
    return route.fulfill({
      json: {
        results: widgets.map((w) => ({
          widgetId: w.id,
          columns: columnsFor(w.spec),
          rows: rowsFor(w.spec),
          rowKeys: w.spec.query.dimensions.length ? KEYS : null,
          filterNotes: [],
        })),
      },
    });
  });

  const start = Date.now();
  await page.goto('/dashboards/overview');
  await expect(page.getByRole('heading', { level: 1, name: 'Management Overview' })).toBeVisible();
  for (const w of widgets) await expect(page.getByRole('article', { name: w.spec.title, exact: true })).toBeVisible();
  await expect(page.getByText('Loading the widget data')).toHaveCount(0);
  const elapsed = Date.now() - start;
  test.info().annotations.push({ type: 'load-time-ms', description: String(elapsed) });
  console.log(`REQ-071 Management Overview load time: ${elapsed} ms (target < 2000 ms)`);

  expect(queries).toBe(1);
  for (const w of widgets) expect(w.spec.title).not.toMatch(DEFERRED);
  await expect(page.getByRole('button', { name: 'Add widget' })).toHaveCount(0);
  await expect(page.getByText('View only')).toBeVisible();
});
