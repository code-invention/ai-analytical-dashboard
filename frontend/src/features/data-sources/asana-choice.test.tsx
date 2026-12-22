import { render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { afterEach, beforeAll, expect, it, vi } from 'vitest';
import type { Connector } from './api';
import { ConnectDialog } from './ConnectDialog';
import { firstOpenStep } from './sync';

beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function showModal() {
    this.setAttribute('open', '');
    this.querySelector<HTMLElement>('input, button')?.focus();
  };
  HTMLDialogElement.prototype.close = function close() {
    this.removeAttribute('open');
  };
});
afterEach(() => vi.unstubAllGlobals());

// Step 3 of the Asana connect dialog (AIAD-499). The API is mocked; the names are synthetic.
type Reply = { status: number; body?: unknown };
const ok = (body: unknown, status = 200): Reply => ({ status, body });
const card = (extra: Partial<Connector> = {}) =>
  ({
    source: 'asana',
    enabled: true,
    status: 'connected',
    paused: false,
    lastSuccessAt: null,
    lastRun: null,
    counts: {},
    filters: {},
    firstImport: { state: 'none', runAfter: null },
    ...extra,
  }) as Connector;

const SPACES = 'GET /api/admin/connectors/asana/workspaces';
const LIST = (workspace: string) => `GET /api/admin/connectors/asana/projects?workspace=${workspace}`;
const PUT = 'PUT /api/admin/connectors/asana';
const WINDOW = 'GET /api/admin/connectors/first-import-window';
const outside = ok({ insideBusinessHours: false, startsAt: '2026-12-08T20:00:00+01:00' });
const northwind = [{ id: '9001', name: 'Northwind Demo' }];
const named = (names: string[], first = 1001) => names.map((name, i) => ({ id: String(first + i), name }));
const some = named(['Website relaunch', 'Brand guide', 'Onboarding']);

type Routes = Record<string, Reply | (() => Reply)>;

async function setup(connector: Connector, routes: Routes) {
  const calls: { key: string; body: unknown }[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string, init?: RequestInit) => {
      const key = `${init?.method ?? 'GET'} ${path}`;
      if (path === '/api/me') {
        const t = { id: 't', name: 'T', roles: ['admin'] };
        return Response.json({ userId: 'u1', activeTenant: t, roles: ['admin'], tenants: [t] });
      }
      if (path === '/api/auth/csrf') return Response.json({ token: 'x' });
      if (key === 'GET /api/admin/connectors') return Response.json([connector]);
      const route = routes[key];
      if (!route) return new Response(null, { status: 404 });
      calls.push({ key, body: init?.body ? JSON.parse(String(init.body)) : undefined });
      const reply = typeof route === 'function' ? route() : route;
      return Response.json(reply.body ?? {}, { status: reply.status });
    }),
  );
  render(
    <QueryClientProvider client={new QueryClient()}>
      <ConnectDialog tenantId="t" source="asana" startAt="sync" onClose={vi.fn()} />
    </QueryClientProvider>,
  );
  const dialog = await screen.findByRole('dialog');
  return { dialog, calls, writes: () => calls.filter((c) => c.key.startsWith('PUT')), count: (key: string) => calls.filter((c) => c.key === key).length };
}
const next = (dialog: HTMLElement) => userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));

it('[REQ-098] [REQ-076] one workspace: the step shows its name and its projects, the heading has the focus, and the save is sorted', async () => {
  const { dialog, writes } = await setup(card(), {
    [SPACES]: ok(northwind),
    [LIST('9001')]: ok(some),
    [PUT]: ok({ reconcileQueued: false }),
    [WINDOW]: outside,
  });
  expect(screen.getByRole('heading', { level: 2, name: 'Connect Asana: Choose what to sync' })).toHaveFocus();
  expect(await within(dialog).findByRole('checkbox', { name: 'Brand guide' })).toBeInTheDocument();
  expect((await axe(dialog)).violations).toEqual([]);
  expect(within(dialog).getByText('Northwind Demo')).toBeInTheDocument();
  expect(within(dialog).queryByRole('combobox')).not.toBeInTheDocument();
  expect(within(dialog).getByRole('group', { name: 'Asana projects' })).toBeInTheDocument();
  expect(dialog.textContent).not.toMatch(/\b(9001|1001)\b/);
  await userEvent.click(within(dialog).getByRole('checkbox', { name: 'Onboarding' }));
  await userEvent.click(within(dialog).getByRole('checkbox', { name: 'Website relaunch' }));
  await next(dialog);
  expect(await within(dialog).findByText('The first import starts now.')).toBeInTheDocument();
  expect(writes()).toEqual([{ key: PUT, body: { enabled: true, workspaceGid: '9001', projects: ['1001', '1003'] } }]);
});

it('[REQ-098] two workspaces: the Admin selects a workspace first, then the list shows its projects', async () => {
  const { dialog, count } = await setup(card(), {
    [SPACES]: ok([...northwind, { id: '9002', name: 'Contoso Demo' }]),
    [LIST('9001')]: ok(some),
    [LIST('9002')]: ok(named(['Audit 2027'], 2001)),
  });
  const select = await within(dialog).findByRole('combobox', { name: 'Workspace' });
  expect(select).toHaveValue('');
  expect(within(dialog).queryByRole('checkbox')).not.toBeInTheDocument();
  expect(count(LIST('9001'))).toBe(0);
  await next(dialog);
  expect(within(dialog).getByText('Select a workspace.')).toBeInTheDocument();
  expect(select).toHaveAccessibleDescription('Select a workspace.');
  await userEvent.selectOptions(select, 'Contoso Demo');
  expect(await within(dialog).findByRole('checkbox', { name: 'Audit 2027' })).toBeInTheDocument();
  expect(within(dialog).queryByText('Select a workspace.')).not.toBeInTheDocument();
  await userEvent.selectOptions(select, 'Northwind Demo');
  expect(await within(dialog).findByRole('checkbox', { name: 'Brand guide' })).toBeInTheDocument();
  expect(within(dialog).queryByRole('checkbox', { name: 'Audit 2027' })).not.toBeInTheDocument();
});

it('[REQ-091] more than 10 projects: the search filters by name and "Select all" selects the projects that the list shows', async () => {
  const many = named(Array.from({ length: 12 }, (_, i) => (i < 3 ? `Alpha ${i + 1}` : `Project ${i + 1}`)));
  const { dialog, writes } = await setup(card(), { [SPACES]: ok(northwind), [LIST('9001')]: ok(many), [PUT]: ok({ reconcileQueued: false }), [WINDOW]: outside });
  await within(dialog).findByRole('checkbox', { name: 'Alpha 1' });
  expect(within(dialog).getByRole('status')).toHaveTextContent('12 projects');
  await userEvent.type(within(dialog).getByRole('searchbox', { name: 'Search by name' }), 'alpha');
  expect(within(dialog).getByRole('status')).toHaveTextContent('3 of 12 projects');
  await userEvent.click(within(dialog).getByRole('checkbox', { name: 'Select all' }));
  await userEvent.clear(within(dialog).getByRole('searchbox'));
  expect(within(dialog).getAllByRole('checkbox', { checked: true })).toHaveLength(3);
  expect(within(dialog).getByRole('checkbox', { name: 'Select all' })).toBePartiallyChecked();
  await userEvent.type(within(dialog).getByRole('searchbox'), 'zzz');
  expect(within(dialog).getByRole('status')).toHaveTextContent('No project has this name.');
  await userEvent.clear(within(dialog).getByRole('searchbox'));
  await next(dialog);
  await within(dialog).findByText('The first import starts now.');
  expect(writes()[0].body).toEqual({ enabled: true, workspaceGid: '9001', projects: ['1001', '1002', '1003'] });
});

it('[REQ-091] 10 projects show no search field', async () => {
  const { dialog } = await setup(card(), { [SPACES]: ok(northwind), [LIST('9001')]: ok(named(Array.from({ length: 10 }, (_, i) => `P ${i}`))) });
  await within(dialog).findByRole('checkbox', { name: 'P 1' });
  expect(within(dialog).queryByRole('searchbox')).not.toBeInTheDocument();
});

it('[REQ-098] "Next" with no selected project shows a message and the step stays', async () => {
  const { dialog, writes } = await setup(card(), { [SPACES]: ok(northwind), [LIST('9001')]: ok(some) });
  await within(dialog).findByRole('checkbox', { name: 'Brand guide' });
  await next(dialog);
  expect(await within(dialog).findByRole('alert')).toHaveTextContent('Select at least one project.');
  expect(within(dialog).getByText('Step 3 of 4: Choose what to sync')).toBeInTheDocument();
  expect(writes()).toEqual([]);
});

it('[REQ-098] an empty workspace says so and "Refresh" loads the list again', async () => {
  let projects = ok([]);
  const { dialog, count } = await setup(card(), { [SPACES]: ok(northwind), [LIST('9001')]: () => projects });
  expect(await within(dialog).findByText('AIAD found no project in this workspace.')).toBeInTheDocument();
  projects = ok(some);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Refresh' }));
  expect(await within(dialog).findByRole('checkbox', { name: 'Brand guide' })).toBeInTheDocument();
  expect(count(LIST('9001'))).toBe(2);
});

it.each([
  [403, 'Only an Admin can do this.'],
  [409, /connect Asana again/],
  [502, /could not read the workspaces from Asana/],
  [503, /Asana limits requests/],
])('[REQ-098] the workspace list answers %s with a plain message and "Try again" loads it again', async (status, text) => {
  let reply = ok({}, status);
  const { dialog } = await setup(card(), { [SPACES]: () => reply, [LIST('9001')]: ok(some) });
  expect(await within(dialog).findByText(text)).toBeInTheDocument();
  expect(within(dialog).getByRole('button', { name: 'Next' })).toBeDisabled();
  reply = ok(northwind);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Try again' }));
  expect(await within(dialog).findByRole('checkbox', { name: 'Brand guide' })).toBeInTheDocument();
});

it('[REQ-098] a failed project list shows the message and "Try again" loads it again', async () => {
  let reply = ok({}, 502);
  const { dialog } = await setup(card(), { [SPACES]: ok(northwind), [LIST('9001')]: () => reply });
  expect(await within(dialog).findByText(/could not read the projects from Asana/)).toBeInTheDocument();
  reply = ok(some);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Try again' }));
  expect(await within(dialog).findByRole('checkbox', { name: 'Brand guide' })).toBeInTheDocument();
});

it('[REQ-098] no workspace for this access says so', async () => {
  const { dialog } = await setup(card(), { [SPACES]: ok([]) });
  expect(await within(dialog).findByText('AIAD found no workspace for this access.')).toBeInTheDocument();
  expect(within(dialog).getByRole('button', { name: 'Next' })).toBeDisabled();
});

it('[REQ-091] [REQ-076] removing a saved project shows the confirm step first; "Keep editing" returns the focus; the save carries confirmRemoval', async () => {
  const { dialog, writes } = await setup(card({ filters: { workspaceGid: '9001', projects: ['1001', '1002', '1099'] } }), {
    [SPACES]: ok(northwind),
    [LIST('9001')]: ok(some),
    [PUT]: ok({ reconcileQueued: true }),
    [WINDOW]: outside,
  });
  expect(await within(dialog).findByRole('checkbox', { name: 'Website relaunch' })).toBeChecked();
  expect(within(dialog).getByRole('checkbox', { name: 'Onboarding' })).not.toBeChecked();
  await userEvent.click(within(dialog).getByRole('checkbox', { name: 'Brand guide' }));
  await next(dialog);
  expect(within(dialog).getByText('AIAD removes the projects Brand guide and their tasks at the next reconciliation.')).toBeInTheDocument();
  expect(writes()).toEqual([]);
  const keep = within(dialog).getByRole('button', { name: 'Keep editing' });
  expect(keep).toHaveFocus();
  await userEvent.click(keep);
  expect(within(dialog).getAllByRole('checkbox')[0]).toHaveFocus();
  await next(dialog);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Save and remove' }));
  await within(dialog).findByText('The first import starts now.');
  // The archived project 1099 is not in the list: it stays in the save.
  expect(writes()).toEqual([{ key: PUT, body: { enabled: true, workspaceGid: '9001', projects: ['1001', '1099'], confirmRemoval: true } }]);
});

it('[REQ-091] a change of the workspace with saved projects shows the confirm step, then saves the new workspace', async () => {
  const { dialog, writes } = await setup(card({ filters: { workspaceGid: '9001', projects: ['1001'] } }), {
    [SPACES]: ok([...northwind, { id: '9002', name: 'Contoso Demo' }]),
    [LIST('9001')]: ok(some),
    [LIST('9002')]: ok(named(['Audit 2027'], 2001)),
    [PUT]: ok({ reconcileQueued: true }),
    [WINDOW]: outside,
  });
  expect(await within(dialog).findByRole('combobox', { name: 'Workspace' })).toHaveValue('9001');
  await userEvent.selectOptions(within(dialog).getByRole('combobox'), 'Contoso Demo');
  await userEvent.click(await within(dialog).findByRole('checkbox', { name: 'Audit 2027' }));
  await next(dialog);
  expect(within(dialog).getByText('AIAD removes the saved projects of the old workspace and their tasks at the next reconciliation.')).toBeInTheDocument();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Save and remove' }));
  await within(dialog).findByText('The first import starts now.');
  expect(writes()).toEqual([{ key: PUT, body: { enabled: true, workspaceGid: '9002', projects: ['2001'], confirmRemoval: true } }]);
});

it('[REQ-098] a failed save shows a plain message and the step stays', async () => {
  const { dialog } = await setup(card(), { [SPACES]: ok(northwind), [LIST('9001')]: ok(some), [PUT]: ok({}, 422) });
  await userEvent.click(await within(dialog).findByRole('checkbox', { name: 'Brand guide' }));
  await next(dialog);
  expect(await within(dialog).findByText('AIAD cannot save this selection. Choose again.')).toBeInTheDocument();
  await waitFor(() => expect(within(dialog).getByRole('button', { name: 'Next' })).toBeEnabled());
});

it('[REQ-089] an Asana source with no saved project opens at step 3, one with a saved project at step 4', () => {
  expect(firstOpenStep(card())).toBe('sync');
  expect(firstOpenStep(card({ filters: { workspaceGid: '9001', projects: ['1001'] } }))).toBe('import');
});
