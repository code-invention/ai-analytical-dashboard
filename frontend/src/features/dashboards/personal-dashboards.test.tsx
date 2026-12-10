import { configure, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import { axe } from 'jest-axe';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { setCsrfToken } from '@/api/client';
import { makeRouter } from '@/router';
import { BUSY_HOST_WAIT_MS, warmUpApp } from '@/test-warmup';

configure({ asyncUtilTimeout: BUSY_HOST_WAIT_MS });
warmUpApp('/dashboards');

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

it('[REQ-033] the tabs show counts and each tab lists its dashboards as cards with badges', async () => {
  routes['GET /api/dashboards'] = () =>
    Response.json([
      { id: 'a', title: 'Mine', kind: 'own', editable: true, prebuilt: false },
      {
        id: 'p',
        title: 'Management Overview',
        kind: 'own',
        editable: true,
        prebuilt: true,
      },
      {
        id: 'b',
        title: 'From a colleague',
        kind: 'shared',
        editable: false,
        prebuilt: false,
      },
    ]);
  const { container } = open('/dashboards');
  expect(await screen.findByText('3 dashboards')).toBeInTheDocument();
  expect(screen.getByRole('tab', { name: /^My dashboards\s*2$/ })).toHaveAttribute('aria-selected', 'true');
  const mine = screen.getByRole('tabpanel', { name: 'My dashboards' });
  expect(within(mine).getByRole('link', { name: 'Mine' })).toHaveAttribute('href', '/dashboards/a');
  expect(within(mine).getByText('Prebuilt')).toBeInTheDocument();
  expect((await axe(container, { rules: { region: { enabled: false } } })).violations).toEqual([]);
  await userEvent.click(screen.getByRole('tab', { name: /^Shared with me\s*1$/ }));
  const shared = screen.getByRole('tabpanel', { name: 'Shared with me' });
  expect(within(shared).getByRole('link', { name: 'From a colleague' })).toBeInTheDocument();
  expect(within(shared).getByText('View only')).toBeInTheDocument();
});

it('[REQ-033] an empty list shows the empty state with its action on each tab', async () => {
  routes['GET /api/dashboards'] = () => Response.json([]);
  open('/dashboards');
  expect(await screen.findByRole('heading', { name: 'No dashboards yet' })).toBeInTheDocument();
  const panel = screen.getByRole('tabpanel');
  expect(within(panel).getByRole('button', { name: 'New dashboard' })).toBeInTheDocument();
  await userEvent.click(screen.getByRole('tab', { name: /^Shared with me\s*0$/ }));
  expect(screen.getByRole('heading', { name: 'Nothing shared with you yet' })).toBeInTheDocument();
});

it('[REQ-033] a failed list load shows the error state and Retry loads the list again', async () => {
  let fail = true;
  routes['GET /api/dashboards'] = () =>
    fail
      ? new Response(null, { status: 500 })
      : Response.json([
          {
            id: 'a',
            title: 'Mine',
            kind: 'own',
            editable: true,
            prebuilt: false,
          },
        ]);
  open('/dashboards');
  expect(await within(await screen.findByRole('main')).findByRole('alert')).toHaveTextContent('Could not load the dashboards');
  fail = false;
  await userEvent.click(screen.getByRole('button', { name: 'Retry' }));
  expect(await screen.findByRole('link', { name: 'Mine' })).toBeInTheDocument();
});

it('[REQ-033] [REQ-076] the New dashboard dialog creates a dashboard and opens it', async () => {
  routes['GET /api/dashboards'] = () => Response.json([]);
  routes['POST /api/dashboards'] = () => Response.json(dashboard(true), { status: 201 });
  routes['GET /api/dashboards/d1'] = () => Response.json(dashboard(true));
  open('/dashboards');
  await screen.findByRole('heading', { name: 'No dashboards yet' });
  await userEvent.click(screen.getAllByRole('button', { name: 'New dashboard' })[0]!);
  const dialog = await screen.findByRole('dialog', { name: 'New dashboard' });
  expect(within(dialog).getByLabelText('Title')).toHaveFocus();
  await userEvent.type(within(dialog).getByLabelText('Title'), '  Delivery ');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Create dashboard' }));
  expect(await screen.findByRole('heading', { level: 1, name: 'Delivery' })).toBeInTheDocument();
  expect(body('/api/dashboards', 'POST')).toEqual({ title: 'Delivery' });
});

it('[REQ-076] an empty title shows an error under the field and focus stays in the dialog; Esc returns focus', async () => {
  routes['GET /api/dashboards'] = () => Response.json([]);
  open('/dashboards');
  await screen.findByRole('heading', { name: 'No dashboards yet' });
  const trigger = screen.getAllByRole('button', { name: 'New dashboard' })[0]!;
  await userEvent.click(trigger);
  const dialog = await screen.findByRole('dialog');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Create dashboard' }));
  expect(within(dialog).getByRole('alert')).toHaveTextContent('Enter a title.');
  expect(within(dialog).getByLabelText('Title')).toHaveAttribute('aria-invalid', 'true');
  expect(dialog).toContainElement(document.activeElement as HTMLElement);
  expect(calls.some((c) => c.init.method === 'POST')).toBe(false);
  await userEvent.keyboard('{Escape}');
  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
  expect(trigger).toHaveFocus();
});

it('[REQ-033] a failed create shows an error under the field and stays on the list', async () => {
  routes['GET /api/dashboards'] = () => Response.json([]);
  routes['POST /api/dashboards'] = () => new Response(null, { status: 500 });
  open('/dashboards');
  await screen.findByRole('heading', { name: 'No dashboards yet' });
  await userEvent.click(screen.getAllByRole('button', { name: 'New dashboard' })[0]!);
  const dialog = await screen.findByRole('dialog');
  await userEvent.type(within(dialog).getByLabelText('Title'), 'Delivery');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Create dashboard' }));
  expect(await within(dialog).findByRole('alert')).toHaveTextContent('Could not create the dashboard');
});

it('[REQ-033] adding a widget from an approved metric saves it to the dashboard', async () => {
  const added: unknown[] = [];
  routes['GET /api/dashboards/d1'] = () => Response.json({ ...dashboard(true), widgets: added });
  routes['POST /api/dashboards/d1/widgets'] = (init) => {
    const widget = {
      id: 'w1',
      x: 0,
      y: 0,
      spec: JSON.parse(init.body as string),
    };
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
  await userEvent.click(screen.getByRole('button', { name: 'Arrange' }));
  const controls = await screen.findByRole('group', {
    name: 'Layout controls for Hours billed',
  });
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
