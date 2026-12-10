import { configure, render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import { afterEach, expect, it, vi } from 'vitest';
import { makeRouter } from '@/router';
import { crumbsFor, navItems } from '@/components/shell/nav';
import { BUSY_HOST_WAIT_MS, warmUpApp } from '@/test-warmup';

configure({ asyncUtilTimeout: BUSY_HOST_WAIT_MS });
warmUpApp('/dashboards');

afterEach(() => vi.unstubAllGlobals());

const spec = (title: string, metric: string) => ({ spec_version: 1, type: 'kpi', title, query: { metric } });
const widgets = [
  { id: 'w1', x: 0, y: 0, createdBy: 'user', spec: spec('Hours', 'hours'), sources: ['moco'] },
  { id: 'w2', x: 0, y: 1, createdBy: 'user', spec: spec('Delivery health per project', 'delivery_health'), sources: ['jira'] },
];
const capacity = { id: 'd5', title: 'Capacity and Delivery', kind: 'shared', editable: false, prebuilt: true };
const overview = { id: 'd9', title: 'Management Overview', kind: 'shared', editable: false, prebuilt: true };

function open(list: unknown[], connectors: string[]) {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string) => {
      if (path === '/api/me')
        return Response.json({ userId: 'u1', activeTenant: { id: 't', name: 'T', roles: ['management'] }, roles: ['management'], tenants: [] });
      if (path === '/api/freshness')
        return Response.json(connectors.map((source) => ({ source, lastSuccessAt: null, status: 'ok', message: '' })));
      if (path === '/api/auth/csrf') return Response.json({ token: 't' });
      if (path === '/api/dashboards') return Response.json(list);
      if (path === '/api/dashboards/d5')
        return Response.json({ ...capacity, widgets });
      if (path === '/api/query')
        return Response.json({
          results: widgets.map((w) => ({ widgetId: w.id, columns: [{ name: 'value' }], rows: [[7]], filterNotes: [] })),
        });
      return new Response(null, { status: 404 });
    }),
  );
  const router = makeRouter(createMemoryHistory({ initialEntries: ['/dashboards/capacity'] }));
  render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

it('[REQ-031] the page opens the seeded Capacity and Delivery dashboard, not the overview, read-only', async () => {
  open([overview, capacity], ['moco', 'jira']);
  expect(await screen.findByRole('heading', { level: 1, name: 'Capacity and Delivery' })).toBeInTheDocument();
  expect(await screen.findByRole('article', { name: 'Hours' })).toBeInTheDocument();
  expect(await screen.findByRole('article', { name: 'Delivery health per project' }, { timeout: 8000 })).toBeInTheDocument();
  expect(screen.getByText('View only')).toBeInTheDocument();
});

it('[REQ-031] without a jira entry the delivery health widget is hidden and no "No data yet" shows', async () => {
  open([capacity], ['moco']);
  expect(await screen.findByRole('article', { name: 'Hours' }, { timeout: 8000 })).toBeInTheDocument();
  expect(screen.queryByRole('article', { name: 'Delivery health per project' })).not.toBeInTheDocument();
  expect(screen.queryByText(/No data yet/)).not.toBeInTheDocument();
});

it('[REQ-031] the page says it is not set up when the tenant has no seeded copy', async () => {
  open([{ ...capacity, prebuilt: false }, overview], ['moco']);
  expect(await screen.findByText(/Capacity and Delivery dashboard is not set up/)).toBeInTheDocument();
});

it('[REQ-031] the sidebar and breadcrumbs know the page and Dashboards is not current there', () => {
  const dashboards = navItems.find((i) => i.to === '/dashboards');
  const own = navItems.find((i) => i.to === '/dashboards/capacity');
  expect(own?.isActive('/dashboards/capacity')).toBe(true);
  expect(dashboards?.isActive('/dashboards/capacity')).toBe(false);
  expect(crumbsFor('/dashboards/capacity').map((c) => c.label)).toEqual(['Home', 'Dashboards', 'Capacity and Delivery']);
});
