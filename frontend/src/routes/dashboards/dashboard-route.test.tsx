import userEvent from '@testing-library/user-event';
import { render, screen, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import { afterEach, expect, it, vi } from 'vitest';
import { makeRouter } from '@/router';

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
  expect(await screen.findByText(/Could not load/)).toBeInTheDocument();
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
