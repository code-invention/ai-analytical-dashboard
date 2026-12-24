import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { axe } from 'jest-axe';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { setCsrfToken } from '@/api/client';
import { AddWidgetDialog } from './AddWidgetDialog';

let posted: unknown[];
// What the test server answers: the connectors, the widgets of the dashboard, and a failing save.
let connectors: string[];
let widgets: unknown[];
let failSave: boolean;

beforeEach(() => {
  setCsrfToken('test-token');
  posted = [];
  connectors = ['moco', 'notion', 'jira', 'hubspot', 'asana'];
  widgets = [];
  failSave = false;
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string, init: RequestInit = {}) => {
      if (path === '/api/freshness')
        return Response.json(connectors.map((source) => ({ source, lastSuccessAt: null, status: 'ok', message: '' })));
      if (path === '/api/dashboards/d1' && (init.method ?? 'GET') === 'GET')
        return Response.json({ id: 'd1', title: 'Mine', editable: true, widgets });
      if (init.method !== 'POST') return new Response(null, { status: 404 });
      if (failSave) return new Response(null, { status: 422 });
      posted.push(JSON.parse(init.body as string));
      return Response.json({ id: 'w1', spec: posted[0] }, { status: 201 });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

function open() {
  const onClose = vi.fn();
  const view = render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { mutations: { retry: false } } })}>
      <AddWidgetDialog dashboardId="d1" onClose={onClose} />
    </QueryClientProvider>,
  );
  return { onClose, view };
}

async function fill(type = 'kpi') {
  const { onClose, view } = open();
  await userEvent.click(screen.getByRole('button', { name: 'Custom widget' }));
  expect(screen.getByLabelText('Widget title')).toHaveFocus();
  await userEvent.type(screen.getByLabelText('Widget title'), 'Hours');
  await userEvent.selectOptions(screen.getByLabelText('Widget type'), type);
  await userEvent.selectOptions(await screen.findByLabelText('Metric'), 'hours');
  return { onClose, view };
}

const save = () => userEvent.click(screen.getByRole('button', { name: 'Add widget' }));

it('[REQ-033] one click adds a ready widget with its name, form and size, and the dialog stays open', async () => {
  const { onClose, view } = open();
  const moco = await screen.findByRole('region', { name: 'MOCO' });
  expect(within(moco).getAllByRole('listitem').map((li) => li.textContent)).toEqual([
    'HoursKPIAdd',
    'Hours per teamBar chartAdd',
    'Hours per personBar chartAdd',
    'Hours per projectBar chartAdd',
    'Absence daysKPIAdd',
    'Absence days per personBar chartAdd',
    'Absence days per teamBar chartAdd',
  ]);
  const notion = await screen.findByRole('region', { name: 'Notion' });
  expect(within(notion).getAllByRole('listitem').map((li) => li.textContent)).toEqual([
    'Notion projectsKPIAdd',
    'Notion projects per statusBar chartAdd',
    'Notion projects per clientBar chartAdd',
  ]);
  expect(await screen.findByRole('region', { name: 'Jira' })).toHaveTextContent('Delivery health per project');
  const hubspot = screen.getByRole('region', { name: 'HubSpot' });
  expect(within(hubspot).getAllByRole('listitem').map((li) => li.textContent)).toEqual([
    'Deals, all stagesKPIAdd',
    'Open dealsKPIAdd',
    'Open deal valueKPIAdd',
    'Open deals per stageBar chartAdd',
    'Open deal value per stageBar chartAdd',
    'Deals per ownerTableAdd',
  ]);
  const asana = screen.getByRole('region', { name: 'Asana' });
  expect(within(asana).getAllByRole('listitem').map((li) => li.textContent)).toEqual([
    'Open tasksKPIAdd',
    'Overdue tasksKPIAdd',
    'Open tasks per projectBar chartAdd',
    'Tasks per projectTableAdd',
  ]);
  expect((await axe(view.container, { rules: { region: { enabled: false } } })).violations).toEqual([]);

  const add = screen.getByRole('button', { name: 'Add Hours per team' });
  await userEvent.click(add);
  // The same button now says that the widget is there, and it keeps the focus.
  expect(await screen.findByRole('button', { name: 'Added: Hours per team' })).toBe(add);
  expect(add).toHaveFocus();
  expect(screen.getByRole('status')).toHaveTextContent('Added Hours per team.');
  expect(posted).toEqual([
    {
      spec_version: 1,
      type: 'bar',
      title: 'Hours per team',
      query: { metric: 'hours', dimensions: ['team'] },
      layout: { w: 12, h: 5 },
    },
  ]);
  // A second click adds no second copy.
  await userEvent.click(add);
  expect(posted).toHaveLength(1);
  expect(onClose).not.toHaveBeenCalled();
  await userEvent.click(screen.getByRole('button', { name: 'Done' }));
  expect(onClose).toHaveBeenCalled();
});

it('[REQ-033] a ready HubSpot widget saves the deal metric and its grouping', async () => {
  open();
  await userEvent.click(await screen.findByRole('button', { name: 'Add Open deals per stage' }));
  await userEvent.click(screen.getByRole('button', { name: 'Add Deals per owner' }));
  await waitFor(() => expect(posted).toHaveLength(2));
  expect(posted).toMatchObject([
    { type: 'bar', query: { metric: 'open_deals', dimensions: ['stage'] }, layout: { w: 12, h: 5 } },
    { type: 'table', query: { metric: 'deals_by_status', dimensions: ['person'] } },
  ]);
});

it('[REQ-033] a widget that the dashboard already has shows as added', async () => {
  widgets = [{ id: 'w9', x: 0, y: 0, spec: { spec_version: 1, type: 'kpi', title: 'All hours', query: { metric: 'hours' } } }];
  open();
  expect(await screen.findByRole('button', { name: 'Added: Hours' })).toHaveAttribute('aria-disabled', 'true');
  await userEvent.click(screen.getByRole('button', { name: 'Added: Hours' }));
  expect(posted).toHaveLength(0);
  expect(screen.getByRole('button', { name: 'Add Hours per team' })).toBeInTheDocument();
});

it('[REQ-033] the ready widgets of Notion, Jira, HubSpot and Asana show only with their connector', async () => {
  connectors = ['moco'];
  open();
  expect(await screen.findByRole('region', { name: 'MOCO' })).toBeInTheDocument();
  await waitFor(() => expect(screen.getByRole('button', { name: 'Add Hours' })).toBeInTheDocument());
  expect(screen.queryByRole('region', { name: 'Jira' })).toBeNull();
  expect(screen.queryByRole('region', { name: 'HubSpot' })).toBeNull();
  expect(screen.queryByRole('region', { name: 'Asana' })).toBeNull();
  expect(screen.queryByRole('region', { name: 'Notion' })).toBeNull();
});

it('[REQ-033] the widget that joins apps is in its own group and saves the project metric', async () => {
  open();
  const joined = await screen.findByRole('region', { name: 'Across apps' });
  expect(within(joined).getAllByRole('listitem').map((li) => li.textContent)).toEqual(['Projects across appsTableAdd']);
  await userEvent.click(within(joined).getByRole('button', { name: 'Add Projects across apps' }));
  await waitFor(() => expect(posted).toHaveLength(1));
  expect(posted[0]).toMatchObject({
    type: 'table',
    query: { metric: 'project_overview', dimensions: ['project'] },
    layout: { w: 12, h: 5 },
  });
});

it('[REQ-033] the widget that joins apps shows with Jira or Asana, and not with MOCO alone', async () => {
  connectors = ['moco', 'asana'];
  const first = open();
  expect(await screen.findByRole('region', { name: 'Across apps' })).toBeInTheDocument();
  first.view.unmount();

  connectors = ['moco', 'hubspot'];
  open();
  await screen.findByRole('region', { name: 'HubSpot' });
  expect(screen.queryByRole('region', { name: 'Across apps' })).not.toBeInTheDocument();
});

it('[REQ-033] a ready Notion widget saves the project metric and its grouping', async () => {
  open();
  await userEvent.click(await screen.findByRole('button', { name: 'Add Notion projects per status' }));
  await waitFor(() => expect(posted).toHaveLength(1));
  expect(posted[0]).toMatchObject({
    type: 'bar',
    query: { metric: 'notion_projects', dimensions: ['status'] },
    layout: { w: 12, h: 5 },
  });
});

it('[REQ-033] a custom absence chart offers the team and the person, and no project', async () => {
  open();
  await userEvent.click(await screen.findByRole('button', { name: 'Custom widget' }));
  await userEvent.selectOptions(screen.getByLabelText('Widget type'), 'bar');
  await userEvent.selectOptions(await screen.findByLabelText('Metric'), 'absence_days');
  const options = within(screen.getByLabelText('Group by')).getAllByRole('option');
  expect(options.map((o) => o.textContent)).toEqual(['No grouping', 'Team', 'Person']);
});

it('[REQ-033] a ready Asana widget saves the task metric and its grouping', async () => {
  open();
  await userEvent.click(await screen.findByRole('button', { name: 'Add Tasks per project' }));
  await waitFor(() => expect(posted).toHaveLength(1));
  expect(posted[0]).toMatchObject({
    type: 'table',
    query: { metric: 'task_status', dimensions: ['project'] },
    layout: { w: 12, h: 5 },
  });
});

it('[REQ-033] a failed save of a ready widget shows an error and the widget stays addable', async () => {
  failSave = true;
  open();
  await userEvent.click(await screen.findByRole('button', { name: 'Add Hours' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Could not add the widget');
  expect(screen.getByRole('button', { name: 'Add Hours' })).toBeInTheDocument();
});

it('[REQ-033] a custom chart can show one row per team, and Back returns to the ready widgets', async () => {
  const { onClose } = await fill('bar');
  await userEvent.selectOptions(screen.getByLabelText('Group by'), 'team');
  await save();
  await waitFor(() => expect(onClose).toHaveBeenCalled());
  expect(posted[0]).toMatchObject({ type: 'bar', query: { metric: 'hours', dimensions: ['team'] } });
  // A deal metric shows one row per stage or per owner, not per team.
  await userEvent.selectOptions(screen.getByLabelText('Metric'), 'open_deals');
  const groups = within(screen.getByLabelText('Group by')).getAllByRole('option');
  expect(groups.map((o) => o.textContent)).toEqual(['No grouping', 'Stage', 'Person']);
  await userEvent.click(screen.getByRole('button', { name: 'Back to ready widgets' }));
  expect(screen.getByRole('button', { name: 'Custom widget' })).toHaveFocus();
});

it('[REQ-033] the custom widget form offers the four forms that fit every metric', async () => {
  open();
  await userEvent.click(screen.getByRole('button', { name: 'Custom widget' }));
  const options = within(screen.getByLabelText('Widget type')).getAllByRole('option');
  expect(options.map((o) => o.textContent)).toEqual(['KPI', 'Line chart', 'Bar chart', 'Table']);
});

it('[REQ-034] saves the comparison period and the target of a KPI widget', async () => {
  const { onClose, view } = await fill();
  await userEvent.selectOptions(screen.getByLabelText('Comparison period'), 'previous_period');
  await userEvent.type(screen.getByLabelText('Target'), '120.5');
  expect((await axe(view.container, { rules: { region: { enabled: false } } })).violations).toEqual([]);
  await save();
  await waitFor(() => expect(onClose).toHaveBeenCalled());
  expect(posted[0]).toMatchObject({
    query: { metric: 'hours', compare_to: 'previous_period', target: 120.5 },
  });
});

it('[REQ-034] a target of 0 is kept and an empty target is left out', async () => {
  await fill();
  await userEvent.type(screen.getByLabelText('Target'), '0');
  await save();
  await waitFor(() => expect(posted).toHaveLength(1));
  expect(posted[0]).toMatchObject({ query: { metric: 'hours', target: 0 } });
  expect((posted[0] as { query: object }).query).not.toHaveProperty('compare_to');
});

it('[REQ-034] a target that is not a number shows an error and saves nothing', async () => {
  await fill();
  await userEvent.type(screen.getByLabelText('Target'), 'abc');
  await save();
  expect(await screen.findByRole('alert')).toHaveTextContent('Enter a number');
  expect(screen.getByLabelText('Target')).toHaveAttribute('aria-invalid', 'true');
  expect(posted).toHaveLength(0);
});

it('[REQ-034] the settings are for KPI widgets only', async () => {
  await fill('line');
  expect(screen.queryByLabelText('Comparison period')).toBeNull();
  expect(screen.queryByLabelText('Target')).toBeNull();
});

it('[REQ-034] a snapshot metric has no comparison field and saves no compare_to', async () => {
  await fill();
  await userEvent.selectOptions(screen.getByLabelText('Comparison period'), 'previous_period');
  await userEvent.selectOptions(screen.getByLabelText('Metric'), 'pipeline');
  expect(screen.queryByLabelText('Comparison period')).toBeNull();
  expect(screen.getByLabelText('Target')).toBeInTheDocument();
  await save();
  await waitFor(() => expect(posted).toHaveLength(1));
  expect((posted[0] as { query: object }).query).not.toHaveProperty('compare_to');
});
