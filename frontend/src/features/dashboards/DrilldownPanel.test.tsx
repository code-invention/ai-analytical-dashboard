import { useRef, useState } from 'react';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import {
  RouterProvider,
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
} from '@tanstack/react-router';
import { axe } from 'jest-axe';
import { afterEach, beforeAll, beforeEach, expect, it, vi } from 'vitest';
import { setCsrfToken } from '@/api/client';
import { WidgetRenderer } from '@/widgets/WidgetRenderer';
import type { QueryResult } from '@/widgets/types';
import type { WidgetSpec } from '@/generated/widget-spec';
import { Dialog } from './Dialog';
import { DrilldownPanel, drillTrigger, type DrillTarget } from './DrilldownPanel';

const CLIENT = '11111111-1111-4111-8111-111111111111';
const BAR = '22222222-2222-4222-8222-222222222222';
const ENTRY = '33333333-3333-4333-8333-333333333333';
const records = {
  columns: [
    { name: 'entry_id', type: 'uuid' },
    { name: 'entry_date', type: 'date' },
    { name: 'person_name', type: 'string' },
    { name: 'hours', type: 'number' },
    { name: 'billable', type: 'boolean' },
    { name: 'client_id', type: 'uuid' },
  ],
  rows: [[ENTRY, '2026-01-05', 'Person A', 7.5, true, CLIENT]],
  truncated: false,
  rowLimit: 500,
  filterNotes: [] as string[],
};

const spec = (type: WidgetSpec['type'], dimensions: string[] = []): WidgetSpec => ({
  spec_version: 1,
  type,
  title: 'Hours by client',
  query: { metric: 'hours', ...(dimensions.length && { dimensions }) },
});

// ECharts loads lazily and is slow on a cold start: load it once before the tests.
beforeAll(() => import('@/widgets/EChart'), 60_000);

let respond: () => Response | Promise<Response>;
const fetchMock = vi.fn();
beforeEach(() => {
  setCsrfToken('t');
  respond = () => Response.json(records);
  fetchMock.mockReset();
  fetchMock.mockImplementation(async (path: string) => {
    if (path === '/api/query/drilldown') return respond();
    // A 403 on a write makes the client fetch a fresh CSRF token once.
    if (path === '/api/auth/csrf') return Response.json({ token: 't' });
    if (path === '/api/me')
      return Response.json({
        userId: 'u',
        activeTenant: { id: 't', name: 'T', roles: ['management'] },
        roles: ['management'],
        tenants: [],
      });
    return new Response(null, { status: 404 });
  });
  vi.stubGlobal('fetch', fetchMock);
});
afterEach(() => vi.unstubAllGlobals());

const body = () => JSON.parse(fetchMock.mock.calls.find((c) => c[0] === '/api/query/drilldown')![1].body);

function Host({ w, data }: { w: WidgetSpec; data: QueryResult }) {
  const [target, setTarget] = useState<DrillTarget | null>(null);
  const seq = useRef(0);
  return (
    <>
      <WidgetRenderer
        spec={w}
        data={data}
        hideTitle
        drill={{
          clientDimension: w.query.dimensions?.[0] === 'client',
          onSelect: (selected, label) =>
            setTarget({
              title: w.title,
              query: w.query,
              ...(selected && { selected }),
              ...(label && { label }),
              trigger: drillTrigger(w.title, selected),
              seq: ++seq.current,
            }),
        }}
      />
      {target && (
        <DrilldownPanel
          key={target.seq}
          target={target}
          globalFilters={{ dateFrom: '2026-01-01' }}
          onClose={() => setTarget(null)}
        />
      )}
    </>
  );
}

function renderIn(ui: React.ReactElement) {
  // A small router gives the links their context; the Client 360 page is a stub.
  const root = createRootRoute({ component: () => ui });
  const client = createRoute({
    getParentRoute: () => root,
    path: '/clients/$id',
    component: () => null,
  });
  const router = createRouter({
    routeTree: root.addChildren([client]),
    history: createMemoryHistory({ initialEntries: ['/'] }),
  });
  const view = render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return { ...view, router };
}

// A grouped result shows the name of each value; the row key is the ID that the API takes.
const grouped: QueryResult = { columns: ['team', 'hours'], rows: [['Platform', 12]], rowKeys: [BAR] };

it('[REQ-028] a bar value selected with the keyboard opens the panel with its records', async () => {
  const user = userEvent.setup();
  renderIn(<Host w={spec('bar', ['team'])} data={grouped} />);
  const trigger = await screen.findByRole('button', {
    name: 'Show records for Platform',
  });
  trigger.focus();
  await user.keyboard('{Enter}');
  // The title names the bar that opened the panel.
  const panel = await screen.findByRole('dialog', {
    name: 'Records: Hours by client \u00b7 Platform',
  });
  expect(await within(panel).findByText('7.5')).toBeInTheDocument();
  expect(within(panel).getByText('Yes')).toBeInTheDocument();
  expect(body()).toMatchObject({
    selected: BAR,
    globalFilters: { dateFrom: '2026-01-01' },
  });
});

it('[REQ-028] a KPI value selected with the mouse opens the panel without a selected value', async () => {
  const user = userEvent.setup();
  renderIn(<Host w={spec('kpi')} data={{ columns: ['hours'], rows: [[42]] }} />);
  await user.click(await screen.findByRole('button', { name: /Show records for Hours/ }));
  await screen.findByRole('dialog');
  await screen.findByText('7.5');
  expect(body()).not.toHaveProperty('selected');
});

it('[REQ-028] a table value selected with the keyboard opens the panel', async () => {
  const user = userEvent.setup();
  renderIn(<Host w={spec('table', ['project'])} data={{ columns: ['project', 'hours'], rows: [[BAR, 3]] }} />);
  const trigger = await screen.findByRole('button', {
    name: `Show records for ${BAR}`,
  });
  trigger.focus();
  await user.keyboard(' ');
  await screen.findByText('7.5');
  expect(body().selected).toBe(BAR);
});

it('[REQ-028] a client name in the records and in a client widget opens Client 360', async () => {
  const user = userEvent.setup();
  const { router } = renderIn(
    <Host
      w={spec('table', ['client'])}
      data={{ columns: ['client', 'hours'], rows: [['Synthetic Client', 3]], rowKeys: [CLIENT] }}
    />,
  );
  const widgetLink = await screen.findByRole('link', {
    name: 'Open Client 360 for Synthetic Client',
  });
  expect(widgetLink).toHaveAttribute('href', `/clients/${CLIENT}`);
  await user.click(screen.getByRole('button', { name: 'Show records for Synthetic Client' }));
  const panel = await screen.findByRole('dialog');
  const link = await within(panel).findByRole('link', {
    name: `Open Client 360 for ${CLIENT}`,
  });
  await user.click(link);
  await waitFor(() => expect(router.state.location.pathname).toBe(`/clients/${CLIENT}`));
  expect(link).toHaveAttribute('href', `/clients/${CLIENT}`);
});

it('[REQ-028][REQ-076] focus moves into the panel and returns to the trigger on Escape', async () => {
  const user = userEvent.setup();
  renderIn(<Host w={spec('kpi')} data={{ columns: ['hours'], rows: [[42]] }} />);
  const trigger = await screen.findByRole('button', {
    name: /Show records for Hours/,
  });
  await user.click(trigger);
  const panel = await screen.findByRole('dialog');
  expect(within(panel).getByRole('heading', { name: 'Records: Hours by client' })).toHaveFocus();
  await user.keyboard('{Escape}');
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  expect(trigger).toHaveFocus();
});

it('[REQ-028] the close button closes the panel and returns focus', async () => {
  const user = userEvent.setup();
  renderIn(<Host w={spec('kpi')} data={{ columns: ['hours'], rows: [[42]] }} />);
  const trigger = await screen.findByRole('button', {
    name: /Show records for Hours/,
  });
  await user.click(trigger);
  await user.click(await screen.findByRole('button', { name: 'Close records panel' }));
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  expect(trigger).toHaveFocus();
});

const target: DrillTarget = { title: 'Hours', query: { metric: 'hours' } };
const panel = () => renderIn(<DrilldownPanel target={target} globalFilters={{}} onClose={() => undefined} />);

it('[REQ-028] shows a loading state, then an empty state', async () => {
  respond = () => Response.json({ ...records, rows: [] });
  panel();
  expect(await screen.findByText('Loading the records')).toBeInTheDocument();
  expect(await screen.findByText('No records')).toBeInTheDocument();
});

it('[REQ-028] shows an error state with Retry', async () => {
  const user = userEvent.setup();
  respond = () => new Response(null, { status: 500 });
  panel();
  expect(await screen.findByText('Could not load the records')).toBeInTheDocument();
  respond = () => Response.json(records);
  await user.click(screen.getByRole('button', { name: 'Retry' }));
  expect(await screen.findByText('7.5')).toBeInTheDocument();
});

it('[REQ-028] tells a user without access in words when the API answers 403', async () => {
  respond = () => new Response(null, { status: 403 });
  panel();
  expect(await screen.findByText('Only Management users can open the records.')).toBeInTheDocument();
});

it('[REQ-028][REQ-076] shows a truncation note and has no axe violations', async () => {
  respond = () => Response.json({ ...records, truncated: true, rowLimit: 500 });
  const { container } = panel();
  expect(await screen.findByText(/first 500 records/)).toBeInTheDocument();
  expect((await axe(container, { rules: { region: { enabled: false } } })).violations).toEqual([]);
});

it('[REQ-028] a dimension value that is null gets no records button and no Client 360 link', async () => {
  renderIn(
    <Host
      w={spec('table', ['client'])}
      data={{
        columns: ['client', 'hours'],
        rows: [
          [null, 1],
          [CLIENT, 3],
        ],
      }}
    />,
  );
  await screen.findByRole('button', { name: `Show records for ${CLIENT}` });
  expect(screen.getAllByRole('button', { name: /^Show records for/ })).toHaveLength(1);
  expect(screen.getAllByRole('link', { name: /Open Client 360/ })).toHaveLength(1);
});

it('[REQ-028] a row with a name and no key ("No team") gets no records button', async () => {
  renderIn(
    <Host
      w={spec('table', ['team'])}
      data={{
        columns: ['team', 'hours'],
        rows: [
          ['No team', 1],
          ['Platform', 3],
        ],
        rowKeys: [null, BAR],
      }}
    />,
  );
  await screen.findByRole('button', { name: 'Show records for Platform' });
  expect(screen.getAllByRole('button', { name: /^Show records for/ })).toHaveLength(1);
  expect(screen.getByText('No team')).toBeInTheDocument();
});

it('[REQ-028] the records show names and readable headings, and no ID column', async () => {
  panel();
  const table = await screen.findByRole('table');
  const headings = within(table)
    .getAllByRole('columnheader')
    .map((h) => h.textContent);
  expect(headings).toEqual(['Date', 'Person', 'Hours', 'Billable', 'Client']);
  expect(within(table).getByText('5 Jan 2026')).toBeInTheDocument();
  expect(within(table).getByText('Person A')).toBeInTheDocument();
  expect(within(table).queryByText(ENTRY)).not.toBeInTheDocument();
  // The client ID stays as a link to Client 360, not as text.
  expect(within(table).getByRole('link', { name: /Open Client 360/ })).toHaveAttribute('href', `/clients/${CLIENT}`);
});

it('[REQ-028] the records of a joined widget name the app, and an empty figure stays empty', async () => {
  respond = () =>
    Response.json({
      ...records,
      columns: [
        { name: 'source', type: 'string' },
        { name: 'source_project_names', type: 'string' },
        { name: 'hours_30d', type: 'number' },
        { name: 'open_issues', type: 'number' },
        { name: 'open_tasks', type: 'number' },
      ],
      rows: [
        ['asana', 'Portal launch, Portal support', null, null, 3],
        ['jira', 'PORTAL', null, 7, null],
        ['moco', 'Portal in MOCO', 1250.5, null, null],
      ],
    });
  panel();
  const table = await screen.findByRole('table');
  const headings = within(table)
    .getAllByRole('columnheader')
    .map((h) => h.textContent);
  expect(headings).toEqual(['App', 'Projects in the app', 'Hours, last 30 days', 'Open issues', 'Open tasks']);
  const rows = within(table)
    .getAllByRole('row')
    .slice(1)
    .map((r) => within(r).getAllByRole('cell').map((c) => c.textContent));
  expect(rows).toEqual([
    ['Asana', 'Portal launch, Portal support', '', '', '3'],
    ['Jira', 'PORTAL', '', '7', ''],
    ['MOCO', 'Portal in MOCO', '1,250.5', '', ''],
  ]);
});

it('[REQ-028] a null bar value gets no value button', async () => {
  renderIn(
    <Host
      w={spec('bar', ['client'])}
      data={{
        columns: ['client', 'hours'],
        rows: [
          [null, 1],
          [BAR, 12],
        ],
      }}
    />,
  );
  await screen.findByRole('button', { name: `Show records for ${BAR}`, hidden: true });
  expect(screen.getAllByRole('button', { name: /^Show records for/, hidden: true })).toHaveLength(1);
});

it('[REQ-028][REQ-076] Escape in a dialog that opened over the panel closes only the dialog', async () => {
  const user = userEvent.setup();
  const closeDialog = vi.fn();
  const closePanel = vi.fn();
  renderIn(
    <>
      <DrilldownPanel target={target} globalFilters={{}} onClose={closePanel} />
      <Dialog title="Share this dashboard" onClose={closeDialog}>
        <button type="button">Share</button>
      </Dialog>
    </>,
  );
  await screen.findByRole('dialog', { name: 'Records: Hours' });
  screen.getByRole('button', { name: 'Share' }).focus();
  await user.keyboard('{Escape}');
  expect(closeDialog).toHaveBeenCalledTimes(1);
  expect(closePanel).not.toHaveBeenCalled();
});

it('[REQ-028][REQ-076] focus returns to the value button after a click that leaves no focus, and a second selection moves focus to the heading', async () => {
  const user = userEvent.setup();
  renderIn(
    <Host
      w={spec('bar', ['client'])}
      data={{
        columns: ['client', 'hours'],
        rows: [
          [BAR, 12],
          [CLIENT, 5],
        ],
      }}
    />,
  );
  const first = await screen.findByRole('button', { name: `Show records for ${BAR}`, hidden: true });
  // A click on a chart bar leaves the focus on the page body: fireEvent does not focus the button.
  (document.activeElement as HTMLElement | null)?.blur();
  fireEvent.click(first);
  const panel = await screen.findByRole('dialog');
  expect(within(panel).getByRole('heading')).toHaveFocus();
  const second = screen.getByRole('button', { name: `Show records for ${CLIENT}`, hidden: true });
  (document.activeElement as HTMLElement | null)?.blur();
  fireEvent.click(second);
  await waitFor(() => expect(screen.getByRole('dialog').querySelector('h2')).toHaveFocus());
  await user.keyboard('{Escape}');
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  expect(second).toHaveFocus();
});

it('[REQ-028] shows the not-applicable note of the widget when a filter does not apply to the records', async () => {
  respond = () => Response.json({ ...records, filterNotes: ['filter_not_applicable:date'] });
  panel();
  expect(await screen.findByText('Filter does not apply')).toBeInTheDocument();
});

it('[REQ-028] a 422 shows its own text and no Retry button', async () => {
  respond = () => new Response(null, { status: 422 });
  panel();
  expect(await screen.findByText('Drill-down is not possible for this widget.')).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Retry' })).not.toBeInTheDocument();
});

it('[REQ-028] a KPI with a dimension drills on the dimension value of the first row it shows', async () => {
  const user = userEvent.setup();
  renderIn(
    <Host
      w={spec('kpi', ['team'])}
      data={{
        columns: ['team', 'hours'],
        rows: [
          ['Platform', 42],
          ['Design', 5],
        ],
        rowKeys: [BAR, CLIENT],
      }}
    />,
  );
  await user.click(await screen.findByRole('button', { name: /Show records for Hours/ }));
  await screen.findByText('7.5');
  expect(body().selected).toBe(BAR);
  expect(screen.getByRole('dialog', { name: 'Records: Hours by client \u00b7 Platform' })).toBeInTheDocument();
});

it('[REQ-028] a KPI with a null dimension value is not drillable', async () => {
  renderIn(<Host w={spec('kpi', ['client'])} data={{ columns: ['client', 'hours'], rows: [[null, 42]] }} />);
  await screen.findByText('42');
  expect(screen.queryByRole('button', { name: /Show records/ })).not.toBeInTheDocument();
});

it('[REQ-076] the records table header follows the Artifact table style', async () => {
  const user = userEvent.setup();
  renderIn(<Host w={spec('kpi')} data={{ columns: ['hours'], rows: [[42]] }} />);
  await user.click(await screen.findByRole('button', { name: /Show records for Hours/ }));
  const panel = await screen.findByRole('dialog');
  await within(panel).findByText('7.5');
  expect(within(panel).getByRole('columnheader', { name: 'Hours' })).toHaveClass('h-9.5', 'font-mono', 'text-overline', 'text-text-muted');
});
