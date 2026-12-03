import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import { axe } from 'jest-axe';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { setCsrfToken } from '@/api/client';
import { makeRouter } from '@/router';

const me = {
  userId: 'u1',
  activeTenant: { id: 't', name: 'T', roles: ['management'] },
  roles: ['management'],
  tenants: [],
};
const metrics = [
  { key: 'hours_billed', definition_status: 'approved' },
  { key: 'draft_metric', definition_status: 'draft' },
];

type Handler = (init: RequestInit) => Response;
let routes: Record<string, Handler>;
let calls: { path: string; init: RequestInit }[];

beforeEach(() => {
  setCsrfToken('test-token');
  calls = [];
  routes = {
    'GET /api/me': () => Response.json(me),
    'GET /api/metrics': () => Response.json(metrics),
  };
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string, init: RequestInit = {}) => {
      calls.push({ path, init });
      const handler = routes[`${init.method ?? 'GET'} ${path}`];
      return handler ? handler(init) : new Response(null, { status: 404 });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

function open(url: string) {
  const router = makeRouter(createMemoryHistory({ initialEntries: [url] }));
  const client = new QueryClient({
    defaultOptions: { mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

const body = (path: string, method: string) =>
  JSON.parse(calls.find((c) => c.path === path && c.init.method === method)?.init.body as string);

const dashboard = (editable: boolean) => ({
  id: 'd1',
  title: 'Delivery',
  kind: editable ? 'own' : 'shared',
  editable,
  widgets: [],
});

it('[REQ-033] the list separates my dashboards from the ones shared with me', async () => {
  routes['GET /api/dashboards'] = () =>
    Response.json([
      { id: 'a', title: 'Mine', kind: 'own', editable: true, prebuilt: false },
      { id: 'b', title: 'From a colleague', kind: 'shared', editable: false, prebuilt: false },
    ]);
  const { container } = open('/dashboards');
  const mine = await screen.findByRole('region', { name: 'My dashboards' });
  expect(within(mine).getByRole('link', { name: 'Mine' })).toHaveAttribute('href', '/dashboards/a');
  const shared = screen.getByRole('region', { name: 'Shared with me' });
  expect(within(shared).getByRole('link', { name: 'From a colleague' })).toBeInTheDocument();
  expect(within(shared).getByText('View only')).toBeInTheDocument();
  expect((await axe(container, { rules: { region: { enabled: false } } })).violations).toEqual([]);
});

it('[REQ-033] an empty list shows the next step', async () => {
  routes['GET /api/dashboards'] = () => Response.json([]);
  open('/dashboards');
  expect(await screen.findByText('You have no dashboards yet. Create one to start.')).toBeInTheDocument();
  expect(screen.getByText('No dashboard is shared with you.')).toBeInTheDocument();
});

it('[REQ-033] a failed list load shows an error', async () => {
  routes['GET /api/dashboards'] = () => new Response(null, { status: 500 });
  open('/dashboards');
  expect(await screen.findByRole('alert')).toHaveTextContent('Could not load the dashboards');
});

it('[REQ-033] creating a dashboard posts the title and opens the new dashboard', async () => {
  routes['GET /api/dashboards'] = () => Response.json([]);
  routes['POST /api/dashboards'] = () => Response.json(dashboard(true), { status: 201 });
  routes['GET /api/dashboards/d1'] = () => Response.json(dashboard(true));
  open('/dashboards');
  await userEvent.type(await screen.findByLabelText('Dashboard title'), '  Delivery ');
  await userEvent.click(screen.getByRole('button', { name: 'Create dashboard' }));
  expect(await screen.findByRole('heading', { level: 1, name: 'Delivery' })).toBeInTheDocument();
  expect(body('/api/dashboards', 'POST')).toEqual({ title: 'Delivery' });
});

it('[REQ-033] a failed create shows an error and stays on the list', async () => {
  routes['GET /api/dashboards'] = () => Response.json([]);
  routes['POST /api/dashboards'] = () => new Response(null, { status: 500 });
  open('/dashboards');
  await userEvent.type(await screen.findByLabelText('Dashboard title'), 'Delivery');
  await userEvent.click(screen.getByRole('button', { name: 'Create dashboard' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Could not create the dashboard');
});

it('[REQ-033] adding a widget from an approved metric saves it to the dashboard', async () => {
  const added: unknown[] = [];
  routes['GET /api/dashboards/d1'] = () => Response.json({ ...dashboard(true), widgets: added });
  routes['POST /api/dashboards/d1/widgets'] = (init) => {
    const widget = { id: 'w1', x: 0, y: 0, spec: JSON.parse(init.body as string) };
    added.push(widget);
    return Response.json(widget, { status: 201 });
  };
  routes['PUT /api/dashboards/d1/layout'] = () => new Response(null, { status: 204 });
  open('/dashboards/d1');
  await userEvent.click(await screen.findByRole('button', { name: 'Add widget' }));
  const dialog = await screen.findByRole('dialog', { name: 'Add a widget' });
  expect(within(dialog).getByLabelText('Widget title')).toHaveFocus();
  expect(within(dialog).queryByRole('option', { name: 'Draft metric' })).toBeNull();
  await userEvent.type(within(dialog).getByLabelText('Widget title'), 'Hours billed');
  await userEvent.selectOptions(within(dialog).getByLabelText('Widget type'), 'line');
  await userEvent.selectOptions(await within(dialog).findByLabelText('Metric'), 'hours_billed');
  expect((await axe(dialog, { rules: { region: { enabled: false } } })).violations).toEqual([]);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Add widget' }));
  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
  expect(body('/api/dashboards/d1/widgets', 'POST')).toEqual({
    spec_version: 1,
    type: 'line',
    title: 'Hours billed',
    query: { metric: 'hours_billed' },
    layout: { w: 4, h: 3 },
  });
  expect(screen.getByRole('button', { name: 'Add widget' })).toHaveFocus();
  // The new widget shows up and its layout control works without a reload.
  const controls = await screen.findByRole('group', { name: 'Layout controls for Hours billed' });
  await userEvent.click(within(controls).getByRole('button', { name: 'Move right' }));
  await waitFor(() =>
    expect(body('/api/dashboards/d1/layout', 'PUT')).toContainEqual(expect.objectContaining({ widgetId: 'w1', x: 1 })),
  );
});

it('[REQ-033] a failed widget save keeps the dialog open with an error', async () => {
  routes['GET /api/dashboards/d1'] = () => Response.json(dashboard(true));
  routes['POST /api/dashboards/d1/widgets'] = () => new Response(null, { status: 422 });
  open('/dashboards/d1');
  await userEvent.click(await screen.findByRole('button', { name: 'Add widget' }));
  const dialog = await screen.findByRole('dialog');
  await userEvent.type(within(dialog).getByLabelText('Widget title'), 'X');
  await userEvent.selectOptions(await within(dialog).findByLabelText('Metric'), 'hours_billed');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Add widget' }));
  expect(await within(dialog).findByRole('alert')).toHaveTextContent('Could not add the widget');
});

it('[REQ-033] Escape closes the dialog and Tab stays inside it', async () => {
  routes['GET /api/dashboards/d1'] = () => Response.json(dashboard(true));
  open('/dashboards/d1');
  await userEvent.click(await screen.findByRole('button', { name: 'Add widget' }));
  const dialog = await screen.findByRole('dialog');
  await userEvent.tab({ shift: true });
  expect(dialog).toContainElement(document.activeElement as HTMLElement);
  await userEvent.tab();
  expect(within(dialog).getByLabelText('Widget title')).toHaveFocus();
  await userEvent.keyboard('{Escape}');
  expect(screen.queryByRole('dialog')).toBeNull();
});

it('[REQ-033] sharing posts the user IDs and confirms', async () => {
  routes['GET /api/dashboards/d1'] = () => Response.json(dashboard(true));
  routes['POST /api/dashboards/d1/shares'] = () => new Response(null, { status: 204 });
  open('/dashboards/d1');
  await userEvent.click(await screen.findByRole('button', { name: 'Share' }));
  const dialog = await screen.findByRole('dialog', {
    name: 'Share this dashboard',
  });
  await userEvent.type(within(dialog).getByLabelText('User IDs'), 'u2, u3');
  expect((await axe(dialog, { rules: { region: { enabled: false } } })).violations).toEqual([]);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Share dashboard' }));
  expect(await within(dialog).findByText('Dashboard shared.')).toBeInTheDocument();
  expect(body('/api/dashboards/d1/shares', 'POST')).toEqual({
    userIds: ['u2', 'u3'],
  });
});

it('[REQ-033] a rejected share shows an error', async () => {
  routes['GET /api/dashboards/d1'] = () => Response.json(dashboard(true));
  routes['POST /api/dashboards/d1/shares'] = () => new Response(null, { status: 422 });
  open('/dashboards/d1');
  await userEvent.click(await screen.findByRole('button', { name: 'Share' }));
  const dialog = await screen.findByRole('dialog');
  await userEvent.type(within(dialog).getByLabelText('User IDs'), 'other-tenant-user');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Share dashboard' }));
  expect(await within(dialog).findByRole('alert')).toHaveTextContent('Could not share');
});

it('[REQ-033] a dashboard shared with me hides the edit controls', async () => {
  routes['GET /api/dashboards/d1'] = () => Response.json(dashboard(false));
  open('/dashboards/d1');
  expect(await screen.findByRole('heading', { level: 1, name: 'Delivery' })).toBeInTheDocument();
  expect(screen.getByText('View only')).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Add widget' })).toBeNull();
  expect(screen.queryByRole('button', { name: 'Share' })).toBeNull();
});
