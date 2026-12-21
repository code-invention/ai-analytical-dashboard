import userEvent from '@testing-library/user-event';
import { render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import { axe } from 'jest-axe';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { setCsrfToken } from '@/api/client';
import { makeRouter } from '@/router';

const PROPOSAL = '33333333-3333-4333-8333-333333333333';
const SESSION = '22222222-2222-4222-8222-222222222222';
const PATH = `/api/approvals/${PROPOSAL}`;

const spec = (title: string) => ({ spec_version: 1, type: 'kpi', title, query: { metric: 'hours' }, layout: { w: 4, h: 2 } });
const widget = (id: string | null, title: string, mark: string, x: number) => ({ id, spec: spec(title), sources: ['moco'], x, y: 0, mark });

// The API ProposalPreview: the proposal, and the dashboard as it will be after Apply.
const preview = (over: Record<string, unknown> = {}) => ({
  id: PROPOSAL,
  sessionId: SESSION,
  status: 'pending',
  hash: 'a'.repeat(64),
  dashboardId: 'd1',
  dashboardTitle: 'Team board',
  isNewDashboard: false,
  steps: [
    { op: 'add', spec: spec('Hours booked') },
    { op: 'change', widget_id: 'w1', spec: spec('Hours this year') },
    { op: 'move', widget_id: 'w2', x: 8, y: 0, w: 4, h: 2 },
    { op: 'remove', widget_id: 'w4' },
  ],
  current: {},
  widgets: [
    widget('w1', 'Hours this year', 'changed', 0),
    widget('w3', 'Billable ratio', 'unchanged', 4),
    widget('w2', 'Hours last year', 'moved', 8),
    { ...widget(null, 'Hours booked', 'new', 0), y: 2 },
  ],
  removed: [{ id: 'w4', spec: spec('Old absences') }],
  ...over,
});

interface Options {
  preview?: Response;
  decision?: number;
}

function open(options: Options = {}) {
  const calls: { path: string; method: string; body?: string }[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string, init: RequestInit = {}) => {
      const method = init.method ?? 'GET';
      calls.push({ path, method, body: typeof init.body === 'string' ? init.body : undefined });
      if (path === '/api/me')
        return Response.json({
          userId: 'u1',
          activeTenant: { id: 't', name: 'T', roles: ['management'] },
          roles: ['management'],
          tenants: [],
        });
      if (path.startsWith(`${PATH}/preview`)) return options.preview ?? Response.json(preview());
      if (path === `${PATH}/approve` || path === `${PATH}/reject`) {
        const status = options.decision ?? (path.endsWith('approve') ? 200 : 204);
        return status === 200
          ? Response.json({ id: 'd9', title: 'Team board', kind: 'own', editable: true, widgets: [] })
          : new Response(null, { status });
      }
      if (path === '/api/query') {
        const { items } = JSON.parse(String(init.body)) as { items: { widgetId: string }[] };
        return Response.json({
          results: items.map((item) => ({
            widgetId: item.widgetId,
            columns: [{ name: 'hours', type: 'number' }],
            rows: [[42]],
            filterNotes: [],
          })),
        });
      }
      if (path.includes('/ai-query'))
        return Response.json({ columns: [{ name: 'stage' }, { name: 'deals' }], rows: [['won', 2]], truncated: false });
      if (path === '/api/dashboards/d9')
        return Response.json({ id: 'd9', title: 'Team board', kind: 'own', editable: true, widgets: [] });
      if (path === '/api/chat/sessions') return Response.json([]);
      return new Response(null, { status: 404 });
    }),
  );
  const router = makeRouter(
    createMemoryHistory({ initialEntries: [`/dashboards/preview/${PROPOSAL}?sessionId=${SESSION}`] }),
  );
  const view = render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return { calls, router, view };
}

beforeEach(() => setCsrfToken('t'));
afterEach(() => vi.unstubAllGlobals());

it('[REQ-042] the preview shows the dashboard after the change set, with a mark on each touched widget', async () => {
  const { calls } = open();
  expect(await screen.findByRole('heading', { level: 1, name: 'Team board' })).toBeInTheDocument();
  expect(screen.getByText('This is a preview. Nothing is saved yet.')).toBeInTheDocument();
  expect(screen.getByText('1 added · 1 changed · 1 removed · 1 moved')).toBeInTheDocument();
  const marks = ['Hours this year', 'Billable ratio', 'Hours last year', 'Hours booked'].map((title) => {
    const frame = screen.getByRole('article', { name: title });
    return within(frame).queryByText(/^(New|Changed|Moved)$/)?.textContent ?? null;
  });
  expect(marks).toEqual(['Changed', null, 'Moved', 'New']);
  const removed = screen.getByRole('region', { name: 'Apply removes these widgets' });
  expect(within(removed).getByText('Old absences')).toBeInTheDocument();
  // The data loads for the widgets of the preview, also for one that has no ID yet.
  expect(await screen.findAllByText('42')).toHaveLength(4);
  expect(calls.some((c) => c.path === `${PATH}/preview?sessionId=${SESSION}`)).toBe(true);
  // Read-only: the user arranges widgets on the dashboard, after Apply.
  expect(screen.queryByRole('button', { name: 'Arrange' })).not.toBeInTheDocument();
});

it('[REQ-042] the preview reads a new AI query from its step, and a kept one from its widget', async () => {
  const sql = 'SELECT stage, sum(deal_count) AS deals FROM v_pipeline GROUP BY stage';
  const ai = (id: string | null, title: string, mark: string, step: number | null, x: number) => ({
    id,
    spec: { spec_version: 1, type: 'table', title, query: { ai_query: true }, layout: { w: 4, h: 3 } },
    sources: [],
    x,
    y: 0,
    mark,
    sql,
    step,
  });
  const added = ai(null, 'New deals', 'new', 0, 8);
  const body = preview({
    steps: [{ op: 'add', spec: added.spec, sql }],
    widgets: [widget('w1', 'Hours this year', 'unchanged', 0), ai('w5', 'Kept deals', 'unchanged', null, 4), added],
    removed: [],
  });
  const { calls } = open({ preview: Response.json(body) });
  for (const title of ['Kept deals', 'New deals']) {
    const frame = await screen.findByRole('article', { name: title });
    expect(await within(frame).findByText('won')).toBeInTheDocument();
    expect(within(frame).getByText('AI query, not an approved metric')).toBeInTheDocument();
  }
  const paths = calls.map((c) => c.path);
  expect(paths).toContain('/api/widgets/w5/ai-query');
  expect(paths).toContain(`${PATH}/steps/0/ai-query?sessionId=${SESSION}`);
  // Only the metric widget is in the batch, and no request sends the SQL.
  const batched = calls
    .filter((c) => c.path === '/api/query')
    .flatMap((c) => (JSON.parse(c.body!) as { items: { widgetId: string }[] }).items.map((item) => item.widgetId));
  expect(new Set(batched)).toEqual(new Set(['w1']));
  expect(calls.some((c) => c.body?.includes('SELECT'))).toBe(false);
});

it('[REQ-043] Apply posts the hash of the preview and opens the dashboard', async () => {
  const { calls, router } = open();
  await userEvent.setup().click(await screen.findByRole('button', { name: 'Apply to dashboard' }));
  await waitFor(() => expect(router.state.location.pathname).toBe('/dashboards/d9'));
  const call = calls.find((c) => c.path === `${PATH}/approve`)!;
  expect(JSON.parse(call.body!)).toEqual({ hash: 'a'.repeat(64) });
  expect(await screen.findByText('Applied. The dashboard has the changes.')).toBeInTheDocument();
});

it('[REQ-043] a new dashboard is created from its preview', async () => {
  const fresh = preview({ dashboardId: null, dashboardTitle: 'Team hours', isNewDashboard: true, removed: [] });
  const { router } = open({ preview: Response.json(fresh) });
  expect(await screen.findByRole('heading', { level: 1, name: 'Team hours' })).toBeInTheDocument();
  expect(screen.getByText(/Apply creates this dashboard\./)).toBeInTheDocument();
  await userEvent.setup().click(screen.getByRole('button', { name: 'Create dashboard' }));
  await waitFor(() => expect(router.state.location.pathname).toBe('/dashboards/d9'));
});

it('[REQ-043] Discard rejects the proposal and goes back to the conversation', async () => {
  const { calls, router } = open();
  await userEvent.setup().click(await screen.findByRole('button', { name: 'Discard' }));
  await waitFor(() => expect(router.state.location.pathname).toBe('/chat'));
  expect(router.state.location.search).toEqual({ sessionId: SESSION });
  expect(calls.some((c) => c.path === `${PATH}/reject` && c.method === 'POST')).toBe(true);
  expect(calls.some((c) => c.path === `${PATH}/approve`)).toBe(false);
});

it.each([403, 404, 409])('[REQ-042] a preview that the server refuses with %i shows a message and the way back', async (status) => {
  open({ preview: new Response(null, { status }) });
  expect(await screen.findByRole('alert')).toHaveTextContent('This preview is not available');
  expect(screen.getByRole('heading', { level: 1, name: 'Preview' })).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'Back to chat' })).toHaveAttribute('href', `/chat?sessionId=${SESSION}`);
  expect(screen.queryByRole('button', { name: 'Apply to dashboard' })).not.toBeInTheDocument();
});

it('[REQ-043] a dashboard that changed after the preview cannot be applied: message, buttons locked', async () => {
  const { router } = open({ decision: 409 });
  await userEvent.setup().click(await screen.findByRole('button', { name: 'Apply to dashboard' }));
  expect(await screen.findByText(/can no longer be applied/)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Apply to dashboard' })).toBeDisabled();
  expect(screen.getByRole('button', { name: 'Discard' })).toBeDisabled();
  expect(router.state.location.pathname).toBe(`/dashboards/preview/${PROPOSAL}`);
});

it('[REQ-043] a server error on Apply shows an error and allows a retry', async () => {
  open({ decision: 500 });
  await userEvent.setup().click(await screen.findByRole('button', { name: 'Apply to dashboard' }));
  expect(await screen.findByText('The decision could not be saved. Try again.')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Apply to dashboard' })).toBeEnabled();
});

it('[REQ-076] the preview page has no axe violations and its actions take the keyboard', async () => {
  const { view } = open();
  await screen.findAllByText('42');
  expect((await axe(view.container.querySelector('main')!)).violations).toEqual([]);
  const apply = screen.getByRole('button', { name: 'Apply to dashboard' });
  apply.focus();
  await userEvent.setup().tab();
  expect(screen.getByRole('button', { name: 'Discard' })).toHaveFocus();
});
