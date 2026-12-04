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
];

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
            ? widgets.map((w) => ({ ...w, sources: [w.spec.query.metric === 'pipeline' ? 'hubspot' : 'moco'] }))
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

it('[REQ-029] the overview hides the HubSpot widget when HubSpot is not listed in the freshness call', async () => {
  const calls = open(
    [{ id: 'd9', title: 'Management Overview', kind: 'shared', editable: false, prebuilt: true }],
    [{ source: 'moco', lastSuccessAt: null, status: 'ok', message: '' }],
  );
  expect(await screen.findByRole('article', { name: 'Hours' }, { timeout: 8000 })).toBeInTheDocument();
  expect(screen.queryByRole('article', { name: 'Deals, all stages' })).not.toBeInTheDocument();
  expect(screen.queryByText('Delivery health')).not.toBeInTheDocument();
  await waitFor(() => expect(calls.filter((c) => c === '/api/query')).toHaveLength(1));
});
