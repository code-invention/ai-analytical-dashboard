import { render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import { afterEach, expect, it, vi } from 'vitest';
import { makeRouter } from '@/router';

afterEach(() => vi.unstubAllGlobals());

const spec = (title: string, metric: string) => ({
  spec_version: 1,
  type: 'kpi',
  title,
  query: { metric },
});
const widgets = [
  { id: 'w1', x: 0, y: 0, createdBy: 'user', spec: spec('Hours', 'hours') },
  {
    id: 'w2',
    x: 4,
    y: 0,
    createdBy: 'user',
    spec: spec('Deals, all stages', 'pipeline'),
  },
  {
    id: 'w3',
    x: 8,
    y: 0,
    createdBy: 'user',
    spec: spec('Delivery health', 'delivery_health'),
  },
];
const sourceOf = (metric: string) =>
  ({ pipeline: 'hubspot', delivery_health: 'jira' })[metric] ?? 'moco';

function open(list: unknown[], freshness?: unknown[]) {
  const calls: string[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string) => {
      calls.push(path);
      if (path === '/api/me')
        return Response.json({
          userId: 'u1',
          activeTenant: { id: 't', name: 'T', roles: ['management'] },
          roles: ['management'],
          tenants: [],
        });
      if (path === '/api/freshness' && freshness) return Response.json(freshness);
      if (path === '/api/auth/csrf') return Response.json({ token: 't' });
      if (path === '/api/dashboards') return Response.json(list);
      if (path === '/api/dashboards/d9')
        return Response.json({
          id: 'd9',
          title: 'Management Overview',
          kind: 'shared',
          editable: false,
          widgets: freshness
            ? widgets.map((w) => ({ ...w, sources: [sourceOf(w.spec.query.metric)] }))
            : widgets,
        });
      if (path === '/api/query')
        return Response.json({
          results: widgets.map((w) => ({
            widgetId: w.id,
            columns: [{ name: 'value' }],
            rows: [[7]],
            filterNotes: [],
          })),
        });
      return new Response(null, { status: 404 });
    }),
  );
  const router = makeRouter(
    createMemoryHistory({ initialEntries: ['/dashboards/overview'] }),
  );
  render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return calls;
}

it('[REQ-029] the overview opens the seeded dashboard read-only and loads all widgets in one query', async () => {
  const calls = open([
    { id: 'd9', title: 'Management Overview', kind: 'shared', editable: false, prebuilt: true },
  ]);
  expect(
    await screen.findByRole('heading', {
      level: 1,
      name: 'Management Overview',
    }),
  ).toBeInTheDocument();
  expect(
    await screen.findByRole('article', { name: 'Deals, all stages' }),
  ).toBeInTheDocument();
  expect(screen.getByRole('article', { name: 'Hours' })).toBeInTheDocument();
  expect(screen.getByText('View only')).toBeInTheDocument();
  // The overview filters by period only: hours are not logged per client (Tech Lead, 2026-12-15).
  expect(screen.getByRole('group', { name: 'Period' })).toBeInTheDocument();
  expect(screen.queryByRole('combobox', { name: 'Clients' })).not.toBeInTheDocument();
  expect(calls.some((c) => c.startsWith('/api/clients'))).toBe(false);
  expect(
    screen.queryByRole('button', { name: 'Add widget' }),
  ).not.toBeInTheDocument();
  await waitFor(() => expect(calls.filter((c) => c === '/api/query')).toHaveLength(1));
});

it('[REQ-029] the overview ignores a shared dashboard that only copies the title and says it is not seeded', async () => {
  open([
    { id: 'd1', title: 'Mine', kind: 'own', editable: true, prebuilt: false },
    { id: 'd2', title: 'Management Overview', kind: 'shared', editable: false, prebuilt: false },
  ]);
  expect(
    await screen.findByText(/not set up for this tenant/),
  ).toBeInTheDocument();
});

const prebuilt = [{ id: 'd9', title: 'Management Overview', kind: 'shared', editable: false, prebuilt: true }];
const listed = (...sources: string[]) => sources.map((source) => ({ source, lastSuccessAt: null, status: 'ok', message: '' }));

it('[REQ-029] the overview hides the Jira and HubSpot widgets when they are not listed in the freshness call', async () => {
  const calls = open(prebuilt, listed('moco'));
  expect(await screen.findByRole('article', { name: 'Hours' }, { timeout: 8000 })).toBeInTheDocument();
  expect(screen.queryByRole('article', { name: 'Deals, all stages' })).not.toBeInTheDocument();
  expect(screen.queryByRole('article', { name: 'Delivery health' })).not.toBeInTheDocument();
  await waitFor(() => expect(calls.filter((c) => c === '/api/query')).toHaveLength(1));
});

it('[REQ-029] the overview shows the Jira widget when Jira is listed', async () => {
  open(prebuilt, listed('moco', 'jira'));
  expect(await screen.findByRole('article', { name: 'Delivery health' }, { timeout: 8000 })).toBeInTheDocument();
  expect(screen.queryByRole('article', { name: 'Deals, all stages' })).not.toBeInTheDocument();
});

it('[REQ-029] the overview opens the Management Overview even when another system dashboard is listed first', async () => {
  open([
    { id: 'd5', title: 'Other system dashboard', kind: 'shared', editable: false, prebuilt: true },
    ...prebuilt,
  ]);
  expect(await screen.findByRole('heading', { level: 1, name: 'Management Overview' })).toBeInTheDocument();
});
