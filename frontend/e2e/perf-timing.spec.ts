import { test, expect, type Page } from '@playwright/test';
import { readFileSync } from 'node:fs';

// AIAD-217 (REQ-071): navigation start to all widgets rendered, for the three prebuilt dashboards.
// It needs a seeded perf stack (`aiad seed-synthetic --scale perf`) and a session cookie, so it
// is skipped unless PERF_BASE_URL is set. Run: see perf/README.md. The normal CI run skips it.
const BASE = process.env.PERF_BASE_URL;
const SESSION = process.env.PERF_SESSION_COOKIE;
const RUNS = Number(process.env.PERF_RUNS ?? '10');
const LIMIT_MS = 2000;

test.skip(!BASE || !SESSION, 'set PERF_BASE_URL and PERF_SESSION_COOKIE to run the timing');
test.use({ baseURL: BASE });

const titlesOf = (file: string): { title: string; widgets: { title: string }[] } =>
  JSON.parse(readFileSync(new URL(`../../backend/src/aiad/dashboards/prebuilt/${file}`, import.meta.url), 'utf8'));

// The 95th percentile by the nearest-rank rule.
const p95 = (values: number[]): number => {
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.max(0, Math.ceil(sorted.length * 0.95) - 1)] ?? NaN;
};

async function signIn(page: Page): Promise<void> {
  const { hostname } = new URL(BASE ?? 'http://localhost');
  await page.context().addCookies([
    { name: '__Host-aiad_session', value: SESSION ?? '', domain: hostname, path: '/', secure: true, httpOnly: true },
  ]);
}

const dashboards = [
  { name: 'Management Overview', path: '/dashboards/overview', spec: titlesOf('management_overview.json') },
  { name: 'Capacity and Delivery', path: '/dashboards/capacity', spec: titlesOf('capacity_delivery.json') },
];

for (const { name, path, spec } of dashboards) {
  test(`[REQ-071] ${name} renders all widgets in under 2 s (p95 of ${RUNS} loads)`, async ({ page }) => {
    await signIn(page);
    const times: number[] = [];
    for (let run = 0; run < RUNS; run += 1) {
      const start = Date.now();
      await page.goto(path);
      for (const widget of spec.widgets) {
        await expect(page.getByRole('article', { name: widget.title, exact: true }).first()).toBeVisible();
      }
      await expect(page.locator('[aria-busy="true"]')).toHaveCount(0);
      times.push(Date.now() - start);
    }
    const value = p95(times);
    test.info().annotations.push({ type: 'p95-ms', description: String(value) });
    console.log(`REQ-071 ${name}: p95 ${value} ms of ${times.length} loads (limit ${LIMIT_MS} ms)`);
    expect(value).toBeLessThan(LIMIT_MS);
  });
}

test(`[REQ-071] Client 360 renders in under 2 s (p95 of ${RUNS} loads)`, async ({ page }) => {
  await signIn(page);
  const response = await page.request.get('/api/clients');
  expect(response.ok()).toBe(true);
  const clients = (await response.json()) as { id: string }[];
  expect(clients.length).toBeGreaterThan(0);
  const times: number[] = [];
  for (let run = 0; run < RUNS; run += 1) {
    const start = Date.now();
    await page.goto(`/clients/${clients[0]?.id}`);
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
    await expect(page.getByRole('status').filter({ hasText: 'Loading' })).toHaveCount(0);
    await expect(page.locator('[aria-busy="true"]')).toHaveCount(0);
    times.push(Date.now() - start);
  }
  const value = p95(times);
  test.info().annotations.push({ type: 'p95-ms', description: String(value) });
  console.log(`REQ-071 Client 360: p95 ${value} ms of ${times.length} loads (limit ${LIMIT_MS} ms)`);
  expect(value).toBeLessThan(LIMIT_MS);
});
