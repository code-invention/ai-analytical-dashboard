import { render, screen } from '@testing-library/react';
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
