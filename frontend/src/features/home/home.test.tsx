import { configure, render, screen, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import { axe } from 'jest-axe';
import { afterEach, expect, it, vi } from 'vitest';
import { makeRouter } from '@/router';
import { relativeTime } from './HomePage';
import { BUSY_HOST_WAIT_MS, warmUpApp } from '@/test-warmup';

configure({ asyncUtilTimeout: BUSY_HOST_WAIT_MS });
warmUpApp();

afterEach(() => vi.unstubAllGlobals());

const ago = (ms: number) => new Date(Date.now() - ms).toISOString();

function stub({
  roles = ['management'],
  dashboards = [] as object[],
  sessions = [] as object[],
  freshness = [] as object[],
  failLists = false,
  freshnessStatus = 200,
} = {}) {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string) => {
      if (path === '/api/me')
        return Response.json({
          userId: 'u1',
          name: 'Ada Lovelace',
          activeTenant: { id: 't', name: 'Northwind Demo' },
          roles,
          tenants: [{ id: 't', name: 'Northwind Demo', roles }],
        });
      if (path === '/api/freshness')
        return freshnessStatus === 200 ? Response.json(freshness) : new Response(null, { status: freshnessStatus });
      if (path === '/api/dashboards')
        return failLists ? new Response(null, { status: 403 }) : Response.json(dashboards);
      if (path === '/api/chat/sessions')
        return failLists ? new Response(null, { status: 403 }) : Response.json(sessions);
      return new Response(null, { status: 404 });
    }),
  );
}

function renderHome() {
  const router = makeRouter(createMemoryHistory({ initialEntries: ['/'] }));
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

it('[REQ-083] [REQ-013] a Management user sees greeting, start cards, freshness and recent lists', async () => {
  stub({
    dashboards: Array.from({ length: 6 }, (_, i) => ({
      id: `d${i}`,
      title: `Board ${i}`,
      kind: 'own',
      editable: true,
      prebuilt: false,
    })),
    sessions: [{ id: 's1', title: 'Hours by team', createdAt: ago(8 * 60_000) }],
    freshness: [
      {
        source: 'moco',
        lastSuccessAt: ago(3600_000),
        status: 'ok',
        message: '',
      },
      {
        source: 'hubspot',
        lastSuccessAt: ago(5 * 3600_000),
        status: 'stale',
        message: 'old',
      },
      {
        source: 'jira',
        lastSuccessAt: null,
        status: 'not_connected',
        message: '',
      },
      { source: 'tempo', lastSuccessAt: ago(2 * 3600_000), status: 'failed', message: 'down' },
    ],
  });
  const { container } = renderHome();
  expect(await screen.findByRole('heading', { level: 1, name: 'Welcome, Ada' })).toBeInTheDocument();
  expect(within(screen.getByRole('main')).getByText('Northwind Demo')).toBeInTheDocument();
  const main = within(screen.getByRole('main'));
  expect(main.getByRole('link', { name: 'Management Overview' })).toHaveAttribute('href', '/dashboards/overview');
  expect(main.getByRole('link', { name: 'Ask AI' })).toHaveAttribute('href', '/chat');
  expect(await screen.findByRole('heading', { name: 'Data freshness' })).toBeInTheDocument();
  expect(screen.getByText('Fresh')).toBeInTheDocument();
  expect(screen.getByText('Stale')).toBeInTheDocument();
  expect(screen.getByText('Never synced')).toBeInTheDocument();
  expect(await screen.findByText('Sync failed')).toBeInTheDocument();
  expect(screen.getByText('Hours by team')).toBeInTheDocument();
  expect(screen.queryByRole('link', { name: 'Hours by team' })).not.toBeInTheDocument();
  expect(await screen.findByRole('link', { name: 'Board 0' })).toHaveAttribute('href', '/dashboards/d0');
  expect(screen.queryByRole('link', { name: 'Board 5' })).not.toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'View all conversations' })).toHaveAttribute('href', '/chat');
  expect(within(screen.getByRole('main')).getByRole('status')).toHaveTextContent('System status');
  expect((await axe(container)).violations).toEqual([]);
});

it('[REQ-083] [REQ-013] a user without Management or Admin sees no overview card and no freshness card', async () => {
  stub({ roles: ['employee'] });
  renderHome();
  await screen.findByRole('heading', { name: 'Welcome, Ada', level: 1 });
  const main = within(screen.getByRole('main'));
  expect(main.getByRole('link', { name: 'Dashboards' })).toBeInTheDocument();
  expect(main.queryByRole('link', { name: 'Management Overview' })).not.toBeInTheDocument();
  expect(screen.queryByRole('heading', { name: 'Data freshness' })).not.toBeInTheDocument();
});

it('[REQ-013] a source that failed before any success shows "Sync failed", not "Never synced"', async () => {
  stub({
    roles: ['admin'],
    freshness: [
      { source: 'moco', lastSuccessAt: null, status: 'failed', message: '' },
      { source: 'hubspot', lastSuccessAt: ago(3600_000), status: 'failed', message: '' },
    ],
  });
  renderHome();
  expect(await screen.findAllByText('Sync failed')).toHaveLength(2);
  expect(screen.queryByText('Never synced')).not.toBeInTheDocument();
});

it('[REQ-013] an Admin without Management sees freshness and neither list nor list calls', async () => {
  stub({
    roles: ['admin'],
    failLists: true,
    freshness: [{ source: 'moco', lastSuccessAt: ago(1000), status: 'ok', message: '' }],
  });
  renderHome();
  expect(await screen.findByRole('heading', { name: 'Data freshness' })).toBeInTheDocument();
  expect(await screen.findByText('Fresh')).toBeInTheDocument();
  expect(screen.queryByText('Could not load this list.')).not.toBeInTheDocument();
  expect(screen.queryByRole('heading', { name: 'Your dashboards' })).not.toBeInTheDocument();
  const paths = vi.mocked(fetch).mock.calls.map((c) => c[0]);
  expect(paths).not.toContain('/api/dashboards');
  expect(paths).not.toContain('/api/chat/sessions');
});

it('[REQ-013] freshness shows a loading text, an empty text and an error text', async () => {
  stub({ freshness: [] });
  renderHome();
  expect(await screen.findByText('Loading')).toBeInTheDocument();
  expect(await screen.findByText('No data sources are connected yet.')).toBeInTheDocument();
});

it('[REQ-013] freshness load failure shows an error text', async () => {
  stub({ freshnessStatus: 500 });
  renderHome();
  expect((await screen.findAllByText('Could not load the sync status.')).length).toBeGreaterThan(0);
});

it('[REQ-083] a failed list shows an error text', async () => {
  stub({ failLists: true });
  renderHome();
  expect(await screen.findAllByText('Could not load this list.')).toHaveLength(2);
});

it('[REQ-083] empty lists show a compact empty state with an action', async () => {
  stub();
  renderHome();
  expect(await screen.findByText('No dashboards yet')).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'Go to dashboards' })).toHaveAttribute('href', '/dashboards');
  expect(await screen.findByText('No conversations yet')).toBeInTheDocument();
});

it('[REQ-083] relative times use the boundaries and switch to an English date after 7 days', () => {
  const now = Date.parse('2026-12-04T12:00:00Z');
  expect(relativeTime('2026-12-04T11:59:40Z', now)).toBe('just now');
  expect(relativeTime('2026-12-04T11:59:00Z', now)).toBe('1m ago');
  expect(relativeTime('2026-12-04T11:00:00Z', now)).toBe('1h ago');
  expect(relativeTime('2026-12-04T09:00:00Z', now)).toBe('3h ago');
  expect(relativeTime('2026-12-03T12:00:00Z', now)).toBe('1d ago');
  expect(relativeTime('2026-11-27T12:00:00Z', now)).toBe('27/11/2026');
  expect(relativeTime('2026-12-04T13:00:00Z', now)).toBe('just now');
  expect(relativeTime('not a date', now)).toBe('');
});
