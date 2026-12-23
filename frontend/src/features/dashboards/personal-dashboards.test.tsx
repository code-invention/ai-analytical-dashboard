import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import { axe } from 'jest-axe';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { setCsrfToken } from '@/api/client';
import { makeRouter } from '@/router';
import { warmUpApp } from '@/test-warmup';

warmUpApp('/dashboards');

const me = {
  userId: 'u1',
  activeTenant: { id: 't', name: 'T', roles: ['management'] },
  roles: ['management'],
  tenants: [],
};
const overview = { id: 'p', title: 'Management Overview', kind: 'shared', editable: false, prebuilt: true };

type Handler = (init: RequestInit) => Response;
let routes: Record<string, Handler>;
let calls: { path: string; init: RequestInit }[];

beforeEach(() => {
  setCsrfToken('test-token');
  calls = [];
  routes = {
    'GET /api/me': () => Response.json(me),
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

it('[REQ-033] the tabs show counts and each tab lists its dashboards as cards; the system dashboard is not listed', async () => {
  routes['GET /api/dashboards'] = () =>
    Response.json([
      { id: 'a', title: 'Mine', kind: 'own', editable: true, prebuilt: false },
      overview,
      {
        id: 'b',
        title: 'From a colleague',
        kind: 'shared',
        editable: false,
        prebuilt: false,
      },
    ]);
  const { container } = open('/dashboards');
  // The Management Overview has its own menu item: it is in no tab and not in the count.
  expect(await screen.findByText('2 dashboards')).toBeInTheDocument();
  expect(screen.getByRole('tab', { name: /^My dashboards\s*1$/ })).toHaveAttribute('aria-selected', 'true');
  const mine = screen.getByRole('tabpanel', { name: 'My dashboards' });
  expect(within(mine).getByRole('link', { name: 'Mine' })).toHaveAttribute('href', '/dashboards/a');
  expect((await axe(container, { rules: { region: { enabled: false } } })).violations).toEqual([]);
  await userEvent.click(screen.getByRole('tab', { name: /^Shared with me\s*1$/ }));
  const shared = screen.getByRole('tabpanel', { name: 'Shared with me' });
  expect(within(shared).getByRole('link', { name: 'From a colleague' })).toBeInTheDocument();
  expect(within(shared).getByText('View only')).toBeInTheDocument();
  expect(within(shared).queryByRole('link', { name: 'Management Overview' })).toBeNull();
});

it('[REQ-094] the dashboards of the connected apps show above the tabs, each with a link, and count', async () => {
  routes['GET /api/dashboards'] = () =>
    Response.json([
      { id: 'as', title: 'Asana', kind: 'shared', editable: false, prebuilt: true },
      { id: 'mo', title: 'MOCO', kind: 'shared', editable: false, prebuilt: true },
      { id: 'a', title: 'Mine', kind: 'own', editable: true, prebuilt: false },
      overview,
    ]);
  const { container } = open('/dashboards');
  expect(await screen.findByText('3 dashboards')).toBeInTheDocument();
  const apps = screen.getByRole('region', { name: 'From your apps' });
  expect(within(apps).getAllByRole('link').map((a) => [a.textContent, a.getAttribute('href')])).toEqual([
    ['Asana', '/dashboards/as'],
    ['MOCO', '/dashboards/mo'],
  ]);
  // An app dashboard is in no tab: the tabs hold the dashboards of the user and of colleagues.
  expect(screen.getByRole('tab', { name: /^My dashboards\s*1$/ })).toBeInTheDocument();
  expect(screen.getByRole('tab', { name: /^Shared with me\s*0$/ })).toBeInTheDocument();
  expect(within(apps).queryByRole('link', { name: 'Management Overview' })).toBeNull();
  expect((await axe(container, { rules: { region: { enabled: false } } })).violations).toEqual([]);
});

it('[REQ-094] a ready dashboard without the name of an app shows in the apps part with a neutral mark', async () => {
  routes['GET /api/dashboards'] = () =>
    Response.json([{ id: 'x', title: 'Team board', kind: 'shared', editable: false, prebuilt: true }, overview]);
  open('/dashboards');
  const apps = await screen.findByRole('region', { name: 'From your apps' });
  expect(within(apps).getByRole('link', { name: 'Team board' })).toHaveAttribute('href', '/dashboards/x');
  // No logo of an app: the card has the mark of a dashboard.
  expect(apps.querySelector('img')).toBeNull();
});

it('[REQ-094] without an app dashboard the page has no apps section', async () => {
  routes['GET /api/dashboards'] = () => Response.json([overview]);
  open('/dashboards');
  expect(await screen.findByText('0 dashboards')).toBeInTheDocument();
  expect(screen.queryByRole('region', { name: 'From your apps' })).toBeNull();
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

it('[REQ-033] a new dashboard starts as a copy of the Management Overview with the title of the user', async () => {
  const copy = { id: 'c1', title: 'Copy of Management Overview', kind: 'own', editable: true, widgets: [] };
  routes['GET /api/dashboards'] = () => Response.json([overview]);
  routes['POST /api/dashboards/p/copy'] = () => Response.json(copy, { status: 201 });
  routes['PUT /api/dashboards/c1'] = (init) => Response.json({ ...copy, ...JSON.parse(init.body as string) });
  routes['GET /api/dashboards/c1'] = () => Response.json({ ...copy, title: 'Weekly meeting' });
  open('/dashboards');
  await screen.findByRole('heading', { name: 'No dashboards yet' });
  await userEvent.click(screen.getAllByRole('button', { name: 'New dashboard' })[0]!);
  const dialog = await screen.findByRole('dialog', { name: 'New dashboard' });
  // The copy is the default start: no widget list shows.
  expect(within(dialog).getByRole('radio', { name: 'A copy of the Management Overview' })).toBeChecked();
  expect(within(dialog).queryByRole('checkbox')).toBeNull();
  expect((await axe(dialog, { rules: { region: { enabled: false } } })).violations).toEqual([]);
  await userEvent.type(within(dialog).getByLabelText('Title'), 'Weekly meeting');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Create dashboard' }));
  expect(await screen.findByRole('heading', { level: 1, name: 'Weekly meeting' })).toBeInTheDocument();
  expect(body('/api/dashboards/c1', 'PUT')).toEqual({ title: 'Weekly meeting' });
  expect(calls.some((c) => c.path === '/api/dashboards' && c.init.method === 'POST')).toBe(false);
});

it('[REQ-033] a new dashboard starts with the selected ready widgets, placed side by side', async () => {
  const posted: unknown[] = [];
  routes['GET /api/dashboards'] = () => Response.json([overview]);
  routes['POST /api/dashboards'] = () => Response.json(dashboard(true), { status: 201 });
  routes['GET /api/dashboards/d1'] = () => Response.json(dashboard(true));
  routes['POST /api/dashboards/d1/widgets'] = (init) => {
    const spec = JSON.parse(init.body as string);
    posted.push(spec);
    return Response.json({ id: `w${posted.length}`, x: 0, y: 0, spec }, { status: 201 });
  };
  routes['PUT /api/dashboards/d1/layout'] = () => new Response(null, { status: 204 });
  // MOCO only: no Jira and no HubSpot widget is offered.
  routes['GET /api/freshness'] = () => Response.json([{ source: 'moco', lastSuccessAt: null, status: 'ok', message: '' }]);
  open('/dashboards');
  await screen.findByRole('heading', { name: 'No dashboards yet' });
  await userEvent.click(screen.getAllByRole('button', { name: 'New dashboard' })[0]!);
  const dialog = await screen.findByRole('dialog', { name: 'New dashboard' });
  await userEvent.type(within(dialog).getByLabelText('Title'), 'Delivery');
  await userEvent.click(within(dialog).getByRole('radio', { name: 'Widgets that I select' }));
  expect(within(dialog).getAllByRole('checkbox').map((c) => c.closest('label')?.textContent)).toEqual([
    'HoursKPI',
    'Hours per teamBar chart',
    'Hours per personBar chart',
    'Hours per projectBar chart',
    'Absence daysKPI',
    'Absence days per personBar chart',
    'Absence days per teamBar chart',
  ]);
  expect((await axe(dialog, { rules: { region: { enabled: false } } })).violations).toEqual([]);
  await userEvent.click(within(dialog).getByRole('checkbox', { name: /^Hours per team/ }));
  await userEvent.click(within(dialog).getByRole('checkbox', { name: /^Hours\s*KPI/ }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Create dashboard' }));
  expect(await screen.findByRole('heading', { level: 1, name: 'Delivery' })).toBeInTheDocument();
  // The order of the catalog, not of the clicks.
  expect(posted.map((p) => (p as { title: string }).title)).toEqual(['Hours', 'Hours per team']);
  expect(body('/api/dashboards/d1/layout', 'PUT')).toEqual([
    { widgetId: 'w1', x: 0, y: 0, w: 6, h: 2 },
    { widgetId: 'w2', x: 0, y: 2, w: 12, h: 5 },
  ]);
});

it('[REQ-033] a ready widget is added with one click and can be arranged at once', async () => {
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
  expect(within(dialog).getByRole('button', { name: 'Add Hours' })).toHaveFocus();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Add Hours' }));
  expect(await within(dialog).findByRole('button', { name: 'Added: Hours' })).toBeInTheDocument();
  expect(body('/api/dashboards/d1/widgets', 'POST')).toEqual({
    spec_version: 1,
    type: 'kpi',
    title: 'Hours',
    query: { metric: 'hours', dimensions: [] },
    layout: { w: 6, h: 2 },
  });
  await userEvent.click(within(dialog).getByRole('button', { name: 'Done' }));
  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
  expect(screen.getByRole('button', { name: 'Add widget' })).toHaveFocus();
  // The new widget shows up and its layout control works without a reload.
  await userEvent.click(screen.getByRole('button', { name: 'Arrange' }));
  const controls = await screen.findByRole('group', {
    name: 'Layout controls for Hours',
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
  await userEvent.click(within(dialog).getByRole('button', { name: 'Add Hours' }));
  expect(await within(dialog).findByRole('alert')).toHaveTextContent('Could not add the widget');
});

it('[REQ-033] Escape closes the dialog and Tab stays inside it', async () => {
  routes['GET /api/dashboards/d1'] = () => Response.json(dashboard(true));
  open('/dashboards/d1');
  await userEvent.click(await screen.findByRole('button', { name: 'Add widget' }));
  const dialog = await screen.findByRole('dialog');
  await userEvent.tab({ shift: true });
  expect(within(dialog).getByRole('button', { name: 'Done' })).toHaveFocus();
  await userEvent.tab();
  expect(within(dialog).getByRole('button', { name: 'Add Hours' })).toHaveFocus();
  await userEvent.keyboard('{Escape}');
  expect(screen.queryByRole('dialog')).toBeNull();
});

const widget = { id: 'w1', x: 0, y: 0, spec: { spec_version: 1, type: 'kpi', title: 'Hours', query: { metric: 'hours' } } };
const more = async (item: string) => {
  await userEvent.click(await screen.findByRole('button', { name: 'More actions' }));
  await userEvent.click(screen.getByRole('menuitem', { name: item }));
};

it('[REQ-033] Rename saves the new title and shows it on the page', async () => {
  let title = 'Delivery';
  routes['GET /api/dashboards/d1'] = () => Response.json({ ...dashboard(true), title });
  routes['PUT /api/dashboards/d1'] = (init) => {
    title = JSON.parse(init.body as string).title;
    return Response.json({ ...dashboard(true), title });
  };
  open('/dashboards/d1');
  await more('Rename');
  const dialog = await screen.findByRole('dialog', { name: 'Rename this dashboard' });
  const field = within(dialog).getByLabelText('Title');
  expect(field).toHaveValue('Delivery');
  expect((await axe(dialog, { rules: { region: { enabled: false } } })).violations).toEqual([]);
  await userEvent.clear(field);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Save' }));
  expect(within(dialog).getByRole('alert')).toHaveTextContent('Enter a title.');
  await userEvent.type(field, ' Team week ');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Save' }));
  expect(await screen.findByRole('heading', { level: 1, name: 'Team week' })).toBeInTheDocument();
  expect(screen.queryByRole('dialog')).toBeNull();
  expect(body('/api/dashboards/d1', 'PUT')).toEqual({ title: 'Team week' });
});

it('[REQ-033] Delete asks first, deletes the dashboard and opens the list', async () => {
  routes['GET /api/dashboards/d1'] = () => Response.json(dashboard(true));
  routes['GET /api/dashboards'] = () => Response.json([]);
  routes['DELETE /api/dashboards/d1'] = () => new Response(null, { status: 204 });
  open('/dashboards/d1');
  await more('Delete');
  const dialog = await screen.findByRole('dialog', { name: 'Delete this dashboard?' });
  expect(dialog).toHaveTextContent('"Delivery" and its widgets are deleted');
  // Cancel has the first focus, so Enter deletes nothing.
  expect(within(dialog).getByRole('button', { name: 'Cancel' })).toHaveFocus();
  expect(calls.some((c) => c.init.method === 'DELETE')).toBe(false);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Delete dashboard' }));
  expect(await screen.findByRole('heading', { level: 1, name: 'Dashboards' })).toBeInTheDocument();
  expect(calls.some((c) => c.path === '/api/dashboards/d1' && c.init.method === 'DELETE')).toBe(true);
});

it('[REQ-033] a failed delete keeps the dialog open with an error', async () => {
  routes['GET /api/dashboards/d1'] = () => Response.json(dashboard(true));
  routes['DELETE /api/dashboards/d1'] = () => new Response(null, { status: 500 });
  open('/dashboards/d1');
  await more('Delete');
  const dialog = await screen.findByRole('dialog');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Delete dashboard' }));
  expect(await within(dialog).findByRole('alert')).toHaveTextContent('Could not delete the dashboard');
  expect(screen.getByRole('heading', { level: 1, name: 'Delivery' })).toBeInTheDocument();
});

it('[REQ-033] Remove widget shows in the Arrange mode, asks first and takes the widget off the dashboard', async () => {
  let widgets = [widget];
  routes['GET /api/dashboards/d1'] = () => Response.json({ ...dashboard(true), widgets });
  routes['DELETE /api/widgets/w1'] = () => {
    widgets = [];
    return new Response(null, { status: 204 });
  };
  open('/dashboards/d1');
  expect(await screen.findByRole('article', { name: 'Hours' })).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Remove widget' })).toBeNull();
  await userEvent.click(screen.getByRole('button', { name: 'Arrange' }));
  await userEvent.click(screen.getByRole('button', { name: 'Remove widget' }));
  const dialog = await screen.findByRole('dialog', { name: 'Remove this widget?' });
  expect(dialog).toHaveTextContent('"Hours" leaves this dashboard');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Remove widget' }));
  await waitFor(() => expect(screen.queryByRole('article', { name: 'Hours' })).toBeNull());
  expect(screen.queryByRole('dialog')).toBeNull();
  expect(screen.getByText('This dashboard has no widgets yet.')).toBeInTheDocument();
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
  expect(screen.queryByRole('button', { name: 'More actions' })).toBeNull();
});
