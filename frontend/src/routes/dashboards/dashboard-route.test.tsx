import userEvent from '@testing-library/user-event';
import { configure, render, screen, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import { afterEach, expect, it, vi } from 'vitest';
import { makeRouter } from '@/router';
import { BUSY_HOST_WAIT_MS, warmUpApp } from '@/test-warmup';

configure({ asyncUtilTimeout: BUSY_HOST_WAIT_MS });
warmUpApp('/dashboards');

afterEach(() => vi.unstubAllGlobals());

function open(dashboard: Response, me = true) {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string) =>
      path === '/api/me' && me
        ? Response.json({
            userId: 'u1',
            activeTenant: { id: 't', name: 'T', roles: ['management'] },
            roles: ['management'],
            tenants: [],
          })
        : path.startsWith('/api/dashboards/')
          ? dashboard
          : new Response(null, { status: 404 }),
    ),
  );
  const router = makeRouter(createMemoryHistory({ initialEntries: ['/dashboards/d1'] }));
  render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

const widget = {
  id: 'w1',
  x: 0,
  y: 0,
  createdBy: 'u1',
  spec: { spec_version: 1, type: 'kpi', title: 'Hours billed', query: {} },
};

it('[REQ-026] the dashboard page shows layout controls to the owner', async () => {
  open(
    Response.json({
      id: 'd1',
      title: 'Delivery',
      kind: 'own',
      editable: true,
      widgets: [widget],
    }),
  );
  expect(await screen.findByRole('heading', { level: 1, name: 'Delivery' })).toBeInTheDocument();
  // Clean view first: the layout buttons sit behind Arrange.
  expect(screen.queryByRole('button', { name: 'Move right' })).toBeNull();
  const arrange = screen.getByRole('button', { name: 'Arrange' });
  expect(arrange).toHaveAttribute('aria-pressed', 'false');
  await userEvent.click(arrange);
  expect(arrange).toHaveAttribute('aria-pressed', 'true');
  expect(screen.getByRole('button', { name: 'Move right' })).toBeInTheDocument();
});

it('[REQ-026] the dashboard page shows no layout control on a shared dashboard', async () => {
  open(
    Response.json({
      id: 'd1',
      title: 'Delivery',
      kind: 'shared',
      editable: false,
      widgets: [widget],
    }),
  );
  expect(await screen.findByRole('heading', { level: 2, name: 'Hours billed' })).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Move right' })).not.toBeInTheDocument();
});

it('[REQ-026] the dashboard page shows an error when the load fails', async () => {
  open(new Response(null, { status: 500 }));
  expect((await screen.findAllByText(/Could not load/)).length).toBeGreaterThan(0);
});

it('[REQ-033] the editable page header shows breadcrumbs, Ask AI, Arrange, Share and Add widget', async () => {
  open(Response.json({ id: 'd1', title: 'Delivery', kind: 'own', editable: true, widgets: [widget] }));
  expect(await screen.findByRole('heading', { level: 1, name: 'Delivery' })).toBeInTheDocument();
  for (const name of ['Arrange', 'Share', 'Add widget'])
    expect(screen.getByRole('button', { name })).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'Ask AI about this dashboard' })).toBeInTheDocument();
  const crumbs = within(screen.getByRole('navigation', { name: 'Page breadcrumb' }));
  expect(crumbs.getByRole('link', { name: 'Dashboards' })).toHaveAttribute('href', '/dashboards');
  expect(crumbs.getByText('Delivery')).toHaveAttribute('aria-current', 'page');
});

it('[REQ-033] a view-only dashboard has no Arrange, Share or Add widget control', async () => {
  open(Response.json({ id: 'd1', title: 'Delivery', kind: 'shared', editable: false, widgets: [widget] }));
  expect(await screen.findByRole('heading', { level: 1, name: 'Delivery' })).toBeInTheDocument();
  for (const name of ['Arrange', 'Share', 'Add widget']) expect(screen.queryByRole('button', { name })).toBeNull();
  expect(screen.getByText('View only')).toBeInTheDocument();
});

it('[REQ-033] the page header meta shows the newest sync as a relative time', async () => {
  const { updatedAgo } = await import('./$id');
  const now = Date.parse('2026-12-04T12:00:00Z');
  const sync = (lastSuccessAt: string | null) => ({
    source: 'moco',
    lastSuccessAt,
    status: 'ok' as const,
    message: '',
  });
  expect(updatedAgo(undefined, now)).toBeNull();
  expect(updatedAgo([sync(null)], now)).toBeNull();
  expect(updatedAgo([sync('2026-12-04T11:59:30Z')], now)).toBe('just now');
  expect(updatedAgo([sync('2026-12-04T11:15:00Z'), sync('2026-12-04T11:40:00Z')], now)).toBe('20 min ago');
  expect(updatedAgo([sync('2026-12-04T09:00:00Z')], now)).toBe('3 h ago');
  expect(updatedAgo([sync('2026-12-01T12:00:00Z')], now)).toBe('3 d ago');
});

// AIAD-335: widgets name their sources; Jira and HubSpot widgets need the connector in /api/freshness.
const wd = (id: string, title: string, sources: string[], x: number, y: number) => ({
  id,
  x,
  y,
  createdBy: 'u1',
  sources,
  spec: {
    spec_version: 1,
    type: 'kpi',
    title,
    query: { metric: title },
    layout: { w: 4, h: 3 },
  },
});
const board = {
  id: 'd1',
  title: 'Delivery',
  kind: 'own',
  editable: true,
  widgets: [
    wd('w1', 'Hours billed', ['moco'], 0, 0),
    wd('w2', 'Delivery health', ['jira'], 4, 0),
    wd('w3', 'Deals', ['hubspot'], 8, 0),
    wd('w4', 'Utilization', ['moco'], 0, 3),
  ],
};
const SLOW = { timeout: 8000 };
vi.setConfig({ testTimeout: 20_000 });
const entry = (source: string) => ({
  source,
  lastSuccessAt: null,
  status: 'ok',
  message: '',
});
type Call = { path: string; body?: string };

function openGated(freshness: () => Promise<Response> | Response) {
  const calls: Call[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string, init?: RequestInit) => {
      calls.push({ path, body: init?.body as string | undefined });
      if (path === '/api/me')
        return Response.json({
          userId: 'u1',
          activeTenant: { id: 't', name: 'T', roles: ['management'] },
          roles: ['management'],
          tenants: [],
        });
      if (path === '/api/auth/csrf') return Response.json({ token: 't' });
      if (path === '/api/freshness') return freshness();
      if (path === '/api/query') {
        const items = JSON.parse(init?.body as string).items as {
          widgetId: string;
        }[];
        return Response.json({
          results: items.map((i) => ({
            widgetId: i.widgetId,
            columns: [{ name: 'V' }],
            rows: [[1]],
            filterNotes: [],
          })),
        });
      }
      if (path.endsWith('/layout')) return Response.json({});
      if (path.startsWith('/api/dashboards/')) return Response.json(board);
      return new Response(null, { status: 404 });
    }),
  );
  const router = makeRouter(createMemoryHistory({ initialEntries: ['/dashboards/d1'] }));
  render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return calls;
}
const queried = (calls: Call[]) =>
  calls
    .filter((c) => c.path === '/api/query')
    .map((c) => (JSON.parse(c.body ?? '{}').items as { widgetId: string }[]).map((i) => i.widgetId));

it('[REQ-033] [REQ-029] with only MOCO listed, Jira and HubSpot widgets are not in the page or the query', async () => {
  const calls = openGated(() => Response.json([entry('moco')]));
  expect(await screen.findByRole('heading', { level: 2, name: 'Hours billed' }, SLOW)).toBeInTheDocument();
  expect(screen.getByRole('heading', { level: 2, name: 'Utilization' })).toBeInTheDocument();
  expect(screen.queryByText('Delivery health')).toBeNull();
  expect(screen.queryByText('Deals')).toBeNull();
  expect(screen.queryByText('No data yet')).toBeNull();
  await vi.waitFor(() => expect(queried(calls)).toEqual([['w1', 'w4']]), SLOW);
});

it('[REQ-033] with Jira and HubSpot listed, every widget shows', async () => {
  openGated(() => Response.json([entry('moco'), entry('jira'), entry('hubspot')]));
  for (const title of ['Hours billed', 'Delivery health', 'Deals', 'Utilization'])
    expect(await screen.findByRole('heading', { level: 2, name: title }, SLOW)).toBeInTheDocument();
});

it('[REQ-033] a failed freshness call hides the Jira and HubSpot widgets and shows the others', async () => {
  openGated(() => new Response(null, { status: 500 }));
  expect(await screen.findByRole('heading', { level: 2, name: 'Hours billed' }, SLOW)).toBeInTheDocument();
  expect(screen.queryByText('Delivery health')).toBeNull();
  expect(screen.queryByText('Deals')).toBeNull();
});

it('[REQ-033] a slow freshness call gives exactly one query, after it settled, with the Jira widget', async () => {
  let release: (r: Response) => void = () => undefined;
  const calls = openGated(() => new Promise<Response>((resolve) => (release = resolve)));
  await vi.waitFor(() => expect(calls.some((c) => c.path === '/api/freshness')).toBe(true), SLOW);
  await new Promise((r) => setTimeout(r, 50));
  expect(queried(calls)).toEqual([]);
  expect(screen.queryByText('Delivery health')).toBeNull();
  release(Response.json([entry('moco'), entry('jira')]));
  expect(await screen.findByRole('heading', { level: 2, name: 'Delivery health' }, SLOW)).toBeInTheDocument();
  await vi.waitFor(() => expect(queried(calls)).toEqual([['w1', 'w2', 'w4']]), SLOW);
});

it('[REQ-026] arranging a shown widget saves only the shown widgets', async () => {
  const calls = openGated(() => Response.json([entry('moco')]));
  await userEvent.click(await screen.findByRole('button', { name: 'Arrange' }, SLOW));
  await userEvent.click((await screen.findAllByRole('button', { name: 'Move right' }, SLOW))[0]);
  await vi.waitFor(() => expect(calls.some((c) => c.path.endsWith('/layout'))).toBe(true), SLOW);
  const saved = JSON.parse(calls.find((c) => c.path.endsWith('/layout'))?.body ?? '[]') as { widgetId: string }[];
  expect(saved.map((l) => l.widgetId).sort()).toEqual(['w1', 'w4']);
});
