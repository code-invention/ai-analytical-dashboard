import { render, screen, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import { axe } from 'jest-axe';
import { afterEach, expect, it, vi } from 'vitest';
import { makeRouter } from '@/router';

afterEach(() => vi.unstubAllGlobals());

const ago = (ms: number) => new Date(Date.now() - ms).toISOString();

function stub({
  roles = ['management'],
  dashboards = [] as object[],
  sessions = [] as object[],
  failLists = false,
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

it('[REQ-083] a Management user sees greeting, start cards and recent lists, with no freshness and no system status', async () => {
  stub({
    dashboards: Array.from({ length: 6 }, (_, i) => ({
      id: `d${i}`,
      title: `Board ${i}`,
      kind: 'own',
      editable: true,
      prebuilt: false,
    })),
    sessions: [{ id: 's1', title: 'Hours by team', createdAt: ago(8 * 60_000) }],
  });
  const { container } = renderHome();
  expect(await screen.findByRole('heading', { level: 1, name: 'Welcome, Ada' })).toBeInTheDocument();
  expect(within(screen.getByRole('main')).getByText('Northwind Demo')).toBeInTheDocument();
  const main = within(screen.getByRole('main'));
  expect(main.getByRole('link', { name: 'Management Overview' })).toHaveAttribute('href', '/dashboards/overview');
  expect(main.getByRole('link', { name: 'Ask AI' })).toHaveAttribute('href', '/chat');
  expect(await screen.findByText('Hours by team')).toBeInTheDocument();
  expect(screen.queryByRole('link', { name: 'Hours by team' })).not.toBeInTheDocument();
  expect(await screen.findByRole('link', { name: 'Board 0' })).toHaveAttribute('href', '/dashboards/d0');
  expect(screen.queryByRole('link', { name: 'Board 5' })).not.toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'View all conversations' })).toHaveAttribute('href', '/chat');
  expect(screen.queryByRole('heading', { name: 'Data freshness' })).not.toBeInTheDocument();
  expect(main.queryByText(/System status/)).not.toBeInTheDocument();
  const paths = vi.mocked(fetch).mock.calls.map((c) => c[0]);
  expect(paths).not.toContain('/api/freshness');
  expect(paths).not.toContain('/health');
  expect((await axe(container)).violations).toEqual([]);
});

it('[REQ-094] the recent list shows the dashboards of the user before the ready dashboards of the apps', async () => {
  const ready = ['Asana', 'HubSpot', 'Jira', 'MOCO'].map((title) => ({ id: title, title, kind: 'shared', editable: false, prebuilt: true }));
  const own = ['Plan', 'Sales'].map((title) => ({ id: title, title, kind: 'own', editable: true, prebuilt: false }));
  stub({ dashboards: [...ready, ...own], sessions: [] });
  renderHome();
  const first = await screen.findByRole('link', { name: 'Plan' });
  const links = within(first.closest('ul') as HTMLElement).getAllByRole('link');
  expect(links.map((a) => a.textContent)).toEqual(['Plan', 'Sales', 'Asana', 'HubSpot', 'Jira']);
});

it('[REQ-083] a user without Management or Admin sees no overview card', async () => {
  stub({ roles: ['employee'] });
  renderHome();
  await screen.findByRole('heading', { name: 'Welcome, Ada', level: 1 });
  const main = within(screen.getByRole('main'));
  expect(main.getByRole('link', { name: 'Dashboards' })).toBeInTheDocument();
  expect(main.queryByRole('link', { name: 'Management Overview' })).not.toBeInTheDocument();
});

it('[REQ-083] an Admin without Management sees neither list nor list calls', async () => {
  stub({ roles: ['admin'], failLists: true });
  renderHome();
  await screen.findByRole('heading', { name: 'Welcome, Ada', level: 1 });
  expect(within(screen.getByRole('main')).getByRole('link', { name: 'Dashboards' })).toBeInTheDocument();
  expect(screen.queryByText('Could not load this list.')).not.toBeInTheDocument();
  expect(screen.queryByRole('heading', { name: 'Your dashboards' })).not.toBeInTheDocument();
  const paths = vi.mocked(fetch).mock.calls.map((c) => c[0]);
  expect(paths).not.toContain('/api/dashboards');
  expect(paths).not.toContain('/api/chat/sessions');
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
