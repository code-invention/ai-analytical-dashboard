import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import {
  RouterProvider,
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
} from '@tanstack/react-router';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { setCsrfToken } from '@/api/client';
import { AnswerChart } from './AnswerChart';
import { ChatPanel } from './ChatPanel';

const SESSION = '22222222-2222-4222-8222-222222222222';
const SQL = 'SELECT stage, sum(deal_count) AS deals FROM v_pipeline GROUP BY stage';
// The API AnswerChart as the chat stream and the history send it.
const METRIC = {
  id: 'c0',
  sessionId: SESSION,
  spec: { spec_version: 1, type: 'table', title: 'Hours by team', query: { metric: 'hours', dimensions: ['team'] } },
  sql: null,
};
const AI = {
  id: 'c1',
  sessionId: SESSION,
  spec: { spec_version: 1, type: 'table', title: 'Deals by stage', query: { ai_query: true } },
  sql: SQL,
};
const BOARDS = [
  { id: 'd1', title: 'Team board', kind: 'own', editable: true, prebuilt: false },
  { id: 'd2', title: 'Management Overview', kind: 'shared', editable: false, prebuilt: true },
  { id: 'd3', title: 'Sales board', kind: 'own', editable: true, prebuilt: false },
];
const ADD = `/api/chat/sessions/${SESSION}/charts`;

function stub(options: { boards?: unknown[]; add?: { status: number; body?: unknown } } = {}) {
  const calls: { path: string; method: string; body?: string }[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string, init: RequestInit = {}) => {
      calls.push({ path, method: init.method ?? 'GET', body: typeof init.body === 'string' ? init.body : undefined });
      const json = (body: unknown, status = 200) => ({ ok: status < 400, status, json: async () => body });
      if (path === '/api/query')
        return json({
          results: [{ widgetId: 'chat', columns: [{ name: 'team', type: 'text' }, { name: 'hours', type: 'number' }], rows: [['Alpha', 120]] }],
        });
      if (path.endsWith('/ai-query'))
        return json({ columns: [{ name: 'stage' }, { name: 'deals' }], rows: [['won', 2]], truncated: false });
      if (path === '/api/dashboards') return json(options.boards ?? BOARDS);
      if (path.endsWith('/add'))
        return json(options.add?.body ?? { dashboardId: 'd3', title: 'Sales board', widget: {} }, options.add?.status ?? 201);
      if (path === '/api/chat/sessions') return json([{ id: SESSION, title: 'Show it', createdAt: '2026-12-18T10:00:00Z' }]);
      if (path === `/api/chat/sessions/${SESSION}`)
        return json({
          messages: [
            { role: 'user', text: 'Show it' },
            { role: 'assistant', text: 'Here it is.', widgets: [AI] },
          ],
        });
      return json({}, 404);
    }),
  );
  return calls;
}

// The line under the chart links to the dashboard, so the chart needs a router.
function show(chart: unknown) {
  const root = createRootRoute({ component: () => <AnswerChart chart={chart} /> });
  const board = createRoute({ getParentRoute: () => root, path: '/dashboards/$id', component: () => null });
  const router = createRouter({
    routeTree: root.addChildren([board]),
    history: createMemoryHistory({ initialEntries: ['/'] }),
  });
  const client = new QueryClient();
  const invalidate = vi.spyOn(client, 'invalidateQueries');
  const view = render(
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return { view, invalidate };
}

async function openDialog(user: ReturnType<typeof userEvent.setup>) {
  await user.click(await screen.findByRole('button', { name: 'Add to dashboard' }));
  const dialog = await screen.findByRole('dialog');
  await within(dialog).findByRole('combobox', { name: 'Dashboard' });
  return dialog;
}

const posted = (calls: ReturnType<typeof stub>) => calls.filter((c) => c.path.endsWith('/add'));

beforeEach(() => setCsrfToken('t'));
afterEach(() => vi.unstubAllGlobals());

describe('chart in a chat answer', () => {
  it('[REQ-035] shows a chart on a metric with its data and the button "Add to dashboard"', async () => {
    const calls = stub();
    const { view } = show(METRIC);

    const chart = await screen.findByRole('region', { name: 'Chart: Hours by team' });
    expect(await within(chart).findByRole('table')).toHaveTextContent('Alpha');
    expect(within(chart).getByRole('button', { name: 'Add to dashboard' })).toBeInTheDocument();
    expect(within(chart).queryByText('AI query, not an approved metric')).not.toBeInTheDocument();
    expect(calls.some((c) => c.path === '/api/query')).toBe(true);
    expect((await axe(view.container)).violations).toEqual([]);
  });

  it('[REQ-037] reads the rows of a chart on an AI query by reference and shows the mark and the query', async () => {
    const calls = stub();
    const user = userEvent.setup();
    show(AI);

    const chart = await screen.findByRole('region', { name: 'Chart: Deals by stage' });
    expect(await within(chart).findByRole('table')).toHaveTextContent('won');
    expect(within(chart).getByText('AI query, not an approved metric')).toBeInTheDocument();
    expect(calls.some((c) => c.path === `${ADD}/c1/ai-query`)).toBe(true);
    // The page never sends the SQL, and it runs no metric query for this chart.
    expect(calls.some((c) => c.path === '/api/query' || c.body?.includes('SELECT'))).toBe(false);

    await user.click(within(chart).getByRole('button', { name: 'Show query' }));
    const dialog = await screen.findByRole('dialog', { name: 'Query of "Deals by stage"' });
    expect(dialog).toHaveTextContent(SQL);
    // Nobody approved the query of an answer: the text does not say so.
    expect(dialog).toHaveTextContent('The AI wrote this query. It is not an approved metric');
    expect(dialog).not.toHaveTextContent('a user approved it');
  });

  it('[REQ-043] adds the chart to an own dashboard and names the chart only', async () => {
    const calls = stub();
    const user = userEvent.setup();
    const { invalidate } = show(AI);
    const dialog = await openDialog(user);

    const target = within(dialog).getByRole('combobox', { name: 'Dashboard' });
    // Own dashboards only, then a new one. The first own dashboard is the default.
    expect(within(target).getAllByRole('option').map((o) => o.textContent)).toEqual(['Team board', 'Sales board', 'New dashboard']);
    expect(target).toHaveValue('d1');
    expect(dialog).toHaveTextContent('This chart uses a query of the AI, not an approved metric.');
    expect((await axe(dialog)).violations).toEqual([]);
    await user.selectOptions(target, 'Sales board');
    await user.click(within(dialog).getByRole('button', { name: 'Add' }));

    const status = await screen.findByText('Added to Sales board.');
    expect(within(status.closest('p')!).getByRole('link', { name: 'Open dashboard' })).toHaveAttribute('href', '/dashboards/d3');
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    // One add for each chart here: the button is off, and the focus goes to the way on.
    expect(screen.getByRole('button', { name: 'Add to dashboard' })).toBeDisabled();
    expect(screen.getByRole('link', { name: 'Open dashboard' })).toHaveFocus();
    const [add] = posted(calls);
    expect(add!.path).toBe(`${ADD}/c1/add`);
    expect(JSON.parse(add!.body!)).toEqual({ dashboardId: 'd3' }); // no spec and no SQL
    expect(invalidate).toHaveBeenCalledWith({ queryKey: ['dashboards'] });
  });

  it('[REQ-043] adds the chart to a new dashboard with the title that the user gives', async () => {
    const calls = stub({ add: { status: 201, body: { dashboardId: 'd9', title: 'Pipeline', widget: {} } } });
    const user = userEvent.setup();
    show(METRIC);
    const dialog = await openDialog(user);

    await user.selectOptions(within(dialog).getByRole('combobox', { name: 'Dashboard' }), 'New dashboard');
    const title = within(dialog).getByRole('textbox', { name: 'Title of the new dashboard' });
    expect(title).toHaveValue('Hours by team'); // the title of the chart is the proposal
    await user.clear(title);
    await user.click(within(dialog).getByRole('button', { name: 'Add' }));
    expect(await within(dialog).findByRole('alert')).toHaveTextContent('Enter a title for the new dashboard.');
    expect(title).toHaveAttribute('aria-invalid', 'true');
    expect(posted(calls)).toEqual([]);

    await user.type(title, ' Pipeline ');
    await user.click(within(dialog).getByRole('button', { name: 'Add' }));

    expect(await screen.findByText('Added to Pipeline.')).toBeInTheDocument();
    expect(JSON.parse(posted(calls)[0]!.body!)).toEqual({ title: 'Pipeline' });
  });

  it('[REQ-043] starts with a new dashboard when the user owns none', async () => {
    stub({ boards: [BOARDS[1]] });
    const user = userEvent.setup();
    show(METRIC);
    const dialog = await openDialog(user);

    expect(within(dialog).getByRole('combobox', { name: 'Dashboard' })).toHaveValue('new');
    expect(within(dialog).getByRole('textbox', { name: 'Title of the new dashboard' })).toBeInTheDocument();
  });

  it.each([
    [422, { detail: 'This dashboard already holds 6 widgets on an AI query.' }, 'This dashboard already holds 6 widgets on an AI query.'],
    [404, { detail: 'The chart does not exist.' }, 'The chart or the dashboard no longer exists. Ask the AI for a new chart.'],
    [500, null, 'The chart could not be added. Try again.'],
  ])('[REQ-043] keeps the dialog open and says why after a %i', async (status, body, text) => {
    stub({ add: { status, body } });
    const user = userEvent.setup();
    show(AI);
    const dialog = await openDialog(user);

    await user.click(within(dialog).getByRole('button', { name: 'Add' }));

    expect(await within(dialog).findByRole('alert')).toHaveTextContent(text);
    expect(within(dialog).getByRole('button', { name: 'Add' })).toBeEnabled();
    expect(screen.queryByText(/Added to/)).not.toBeInTheDocument();
  });

  it('[REQ-035] shows a message for a chart that is not valid', async () => {
    stub();
    show({ id: 'c0', spec: METRIC.spec }); // no session

    expect(await screen.findByRole('alert')).toHaveTextContent('The answer contained a chart that could not be shown.');
    expect(screen.queryByRole('button', { name: 'Add to dashboard' })).not.toBeInTheDocument();
  });

  it('[REQ-040] shows the chart of a saved answer when the conversation opens again', async () => {
    const calls = stub();
    const user = userEvent.setup();
    render(
      <QueryClientProvider client={new QueryClient()}>
        <ChatPanel />
      </QueryClientProvider>,
    );
    await user.click(await screen.findByRole('button', { name: 'Show it' }));

    const chart = await screen.findByRole('region', { name: 'Chart: Deals by stage' });
    expect(await within(chart).findByRole('table')).toHaveTextContent('won');
    await waitFor(() => expect(calls.some((c) => c.path === `${ADD}/c1/ai-query`)).toBe(true));
  });
});
