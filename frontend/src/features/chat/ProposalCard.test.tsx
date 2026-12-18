import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import {
  RouterProvider,
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
} from '@tanstack/react-router';
import { renderHook, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import type { ReactNode } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { setCsrfToken } from '@/api/client';
import { ChatPanel } from './ChatPanel';
import { MessageItem } from './MessageItem';
import { ProposalCard } from './ProposalCard';
import { asProposal } from './proposal';
import { useChatStream } from './useChatStream';

const SESSION = '22222222-2222-4222-8222-222222222222';
const spec = (title: string, type = 'kpi') => ({
  spec_version: 1,
  type,
  title,
  query: { metric: 'hours' },
});
const ADD = { op: 'add', spec: spec('Proposed hours') };
// The API WidgetProposal as the chat stream and the history send it.
const raw = (over: Record<string, unknown> = {}) => ({
  id: 'p1',
  sessionId: SESSION,
  status: 'pending',
  hash: 'a'.repeat(64),
  dashboardId: 'd1',
  dashboardTitle: 'Team board',
  isNewDashboard: false,
  steps: [ADD],
  current: {},
  ...over,
});
const MANY = raw({
  steps: [
    ADD,
    { op: 'add', spec: spec('Hours per team', 'bar') },
    { op: 'change', widget_id: 'w1', spec: spec('Hours this year') },
    { op: 'remove', widget_id: 'w2' },
    { op: 'move', widget_id: 'w3', x: 0, y: 4, w: 12, h: 3 },
  ],
  current: { w1: spec('Hours'), w2: spec('Old absences', 'table'), w3: spec('Billable ratio') },
});

function stub(decision = 200) {
  const calls: { path: string; body?: string }[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string, init: RequestInit = {}) => {
      calls.push({
        path,
        body: typeof init.body === 'string' ? init.body : undefined,
      });
      const json = (body: unknown, status = 200) => ({ ok: status < 400, status, json: async () => body });
      if (path === '/api/auth/csrf') return json({ token: 't' });
      if (path === '/api/query')
        return json({ results: [{ widgetId: 'chat', columns: [{ name: 'v', type: 'number' }], rows: [[7]] }] });
      if (path.includes('/ai-query'))
        return json({ columns: [{ name: 'stage' }, { name: 'deals' }], rows: [['won', 2]], truncated: false });
      if (path === '/api/chat/sessions') return json([{ id: SESSION, title: 'Build it', createdAt: '2026-12-18T10:00:00Z' }]);
      if (path === `/api/chat/sessions/${SESSION}`)
        return json({
          messages: [
            { role: 'user', text: 'Build it' },
            { role: 'assistant', text: '', proposals: [MANY] },
          ],
        });
      return json({ id: 'd-new' }, decision);
    }),
  );
  return calls;
}

// The card links to the preview and to the dashboard, so it needs a router.
function page(ui: ReactNode, client = new QueryClient()) {
  const root = createRootRoute({ component: () => <>{ui}</> });
  const child = (path: string) => createRoute({ getParentRoute: () => root, path, component: () => null });
  const router = createRouter({
    routeTree: root.addChildren([child('/dashboards/$id'), child('/dashboards/preview/$proposalId'), child('/chat')]),
    history: createMemoryHistory({ initialEntries: ['/'] }),
  });
  return render(
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

function show(value: unknown, superseded = false) {
  const client = new QueryClient();
  const invalidate = vi.spyOn(client, 'invalidateQueries');
  const view = page(<ProposalCard proposal={asProposal(value)!} superseded={superseded} />, client);
  return { invalidate, view };
}

beforeEach(() => setCsrfToken('t'));
afterEach(() => vi.unstubAllGlobals());

const AI_ADD = {
  op: 'add',
  spec: { spec_version: 1, type: 'table', title: 'Deals by stage', query: { ai_query: true } },
  sql: 'SELECT stage, sum(deal_count) AS deals FROM v_pipeline GROUP BY stage',
};

it('[REQ-042] a proposed widget on an AI query shows live with the mark, read from its step', async () => {
  const calls = stub();
  show(raw({ steps: [AI_ADD] }));
  expect(await screen.findByText('won')).toBeInTheDocument();
  expect(screen.getByText('AI query, not an approved metric')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Show query' })).toBeInTheDocument();
  expect(calls.map((c) => c.path)).toContain(`/api/approvals/p1/steps/0/ai-query?sessionId=${SESSION}`);
  // The server runs its own copy of the SQL: the browser sends none, and no metric query.
  expect(calls.some((c) => c.path === '/api/query' || c.body?.includes('SELECT'))).toBe(false);
});

it('[REQ-042] a closed proposal with an AI query lists the step with the mark and asks for no rows', async () => {
  const calls = stub();
  show(raw({ status: 'approved', hash: null, steps: [AI_ADD] }));
  const steps = await screen.findByRole('list', { name: 'Proposed changes' });
  expect(within(steps).getByText('Deals by stage')).toBeInTheDocument();
  expect(within(steps).getByText('AI query')).toBeInTheDocument();
  expect(calls.some((c) => c.path.includes('/ai-query'))).toBe(false);
});

describe('proposal card', () => {
  it('[REQ-042] a change set with several steps lists each step with its mark, and the counts', async () => {
    stub();
    show(MANY);
    const rows = within(await screen.findByRole('list', { name: 'Proposed changes' })).getAllByRole('listitem');
    expect(rows.map((row) => row.textContent)).toEqual([
      'Proposed hoursKPINew',
      'Hours per teamBar chartNew',
      'Hours this yearKPIChanged',
      'Old absencesTableRemoved',
      'Billable ratioKPIMoved',
    ]);
    expect(screen.getByText('2 added · 1 changed · 1 removed · 1 moved')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Changes to Team board' })).toBeInTheDocument();
  });

  it('[REQ-042] several steps are decided in the preview: the card links to it and has no Apply', async () => {
    stub();
    show(MANY);
    expect(await screen.findByRole('link', { name: 'Open preview' })).toHaveAttribute(
      'href',
      `/dashboards/preview/p1?sessionId=${SESSION}`,
    );
    expect(screen.queryByRole('button', { name: 'Apply' })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Discard' })).toBeInTheDocument();
    // No live chart for a change set with several widgets: the chat stays fast.
    expect(screen.queryByRole('region', { name: 'Proposed widget' })).not.toBeInTheDocument();
  });

  it('[REQ-042] a new dashboard shows its title', async () => {
    stub();
    show(raw({ dashboardId: null, dashboardTitle: 'Team hours', isNewDashboard: true, steps: [ADD, ADD] }));
    expect(await screen.findByRole('heading', { name: 'New dashboard: Team hours' })).toBeInTheDocument();
  });

  it('[REQ-042] one added widget shows live, with Apply and Discard on the card', async () => {
    stub();
    show(raw());
    expect(await screen.findByRole('region', { name: 'Proposed widget' })).toBeInTheDocument();
    expect(screen.queryByRole('region', { name: 'Current widget' })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Apply' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Open preview' })).toBeInTheDocument();
  });

  it('[REQ-042] one changed widget shows the current and the proposed widget side by side', async () => {
    stub();
    show(raw({ steps: [{ op: 'change', widget_id: 'w1', spec: spec('Proposed hours') }], current: { w1: spec('Hours') } }));
    expect(await screen.findByRole('region', { name: 'Current widget' })).toBeInTheDocument();
    expect(screen.getByRole('region', { name: 'Proposed widget' })).toBeInTheDocument();
  });

  it('[REQ-043] Apply posts the hash, refreshes the dashboards and links to the dashboard', async () => {
    const calls = stub();
    const { invalidate } = show(raw({ dashboardId: null, isNewDashboard: true }));
    await userEvent.setup().click(await screen.findByRole('button', { name: 'Apply' }));
    expect(await screen.findByText(/Applied/)).toBeInTheDocument();
    const call = calls.find((c) => c.path === '/api/approvals/p1/approve')!;
    expect(JSON.parse(call.body!)).toEqual({ hash: 'a'.repeat(64) });
    expect(invalidate).toHaveBeenCalledWith({ queryKey: ['dashboards'] });
    // The answer names the dashboard that Apply created.
    expect(screen.getByRole('link', { name: 'Open dashboard' })).toHaveAttribute('href', '/dashboards/d-new');
    expect(screen.queryByRole('button', { name: 'Discard' })).not.toBeInTheDocument();
  });

  it('[REQ-043] Discard leaves the dashboards untouched', async () => {
    const calls = stub();
    const { invalidate } = show(raw());
    await userEvent.setup().click(await screen.findByRole('button', { name: 'Discard' }));
    expect(await screen.findByText(/Discarded. Nothing changed/)).toBeInTheDocument();
    expect(calls.some((c) => c.path === '/api/approvals/p1/reject')).toBe(true);
    expect(invalidate).not.toHaveBeenCalled();
  });

  it.each([403, 404, 409])('[REQ-043] a %i answer is final: message, no buttons', async (code) => {
    stub(code);
    show(raw());
    await userEvent.setup().click(await screen.findByRole('button', { name: 'Apply' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('can no longer be decided');
    expect(screen.queryByRole('button', { name: 'Apply' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Discard' })).not.toBeInTheDocument();
  });

  it('[REQ-043] a server error shows an error and keeps the buttons for a retry', async () => {
    stub(500);
    show(raw());
    await userEvent.setup().click(await screen.findByRole('button', { name: 'Apply' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('could not be saved');
    await waitFor(() => expect(screen.getByRole('button', { name: 'Apply' })).toBeEnabled());
  });

  it('[REQ-076] focus moves to the result after a decision', async () => {
    stub();
    show(raw());
    await userEvent.setup().click(await screen.findByRole('button', { name: 'Discard' }));
    const note = await screen.findByText(/Discarded. Nothing changed/);
    await waitFor(() => expect(note.closest('[tabindex="-1"]')).toHaveFocus());
  });

  it.each([
    ['approved', 'Applied. The dashboard has the changes.'],
    ['rejected', 'Discarded. Nothing changed.'],
    ['ended', 'This proposal ended without a decision.'],
  ])('[REQ-040] a saved proposal that is %s shows its state and no buttons', async (status, text) => {
    stub();
    show({ ...MANY, status, hash: null });
    expect(await screen.findByText(text, { exact: false })).toBeInTheDocument();
    expect(screen.queryByRole('button')).not.toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'Open preview' })).not.toBeInTheDocument();
    expect(screen.queryAllByRole('link', { name: 'Open dashboard' })).toHaveLength(status === 'approved' ? 1 : 0);
  });

  it('[REQ-042] a later message of the user ends a pending proposal', async () => {
    stub();
    show(MANY, true);
    expect(await screen.findByText(/ended without a decision/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Discard' })).not.toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'Open preview' })).not.toBeInTheDocument();
  });

  it('[REQ-042] a proposal event on the stream renders one card per event', async () => {
    const encoder = new TextEncoder();
    const frame = (e: object) => encoder.encode(`data: ${JSON.stringify(e)}

`);
    const body = new ReadableStream<Uint8Array>({
      start(c) {
        c.enqueue(frame({ event: 'proposal', proposal: raw({ id: 'p1' }) }));
        c.enqueue(frame({ event: 'proposal', proposal: raw({ id: 'p2' }) }));
        c.enqueue(frame({ event: 'done' }));
        c.close();
      },
    });
    vi.stubGlobal('fetch', vi.fn(async (path: string) =>
      path === '/api/query'
        ? { ok: true, status: 200, json: async () => ({ results: [{ widgetId: 'chat', columns: [{ name: 'v', type: 'number' }], rows: [[7]] }] }) }
        : { ok: true, status: 200, body },
    ));
    const client = new QueryClient();
    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    );
    const { result } = renderHook(() => useChatStream('s1', []), { wrapper });
    await result.current.send('Add a KPI');
    await waitFor(() => expect(result.current.messages.at(-1)?.proposals).toHaveLength(2));
    page(
      <ul>
        <MessageItem busy={false} message={result.current.messages.at(-1)!} />
      </ul>,
      client,
    );
    expect(await screen.findAllByRole('button', { name: 'Apply' })).toHaveLength(2);
  });

  it('[REQ-076] buttons work with the keyboard and the card has no axe violations', async () => {
    stub();
    const { view } = show(raw());
    await screen.findByRole('region', { name: 'Proposed widget' });
    await waitFor(() => expect(screen.queryByText('Loading the chart data')).not.toBeInTheDocument());
    expect((await axe(view.container)).violations).toEqual([]);
    await userEvent.setup().tab();
    expect(screen.getByRole('button', { name: 'Apply' })).toHaveFocus();
  });

  it('[REQ-076] the list of several steps has no axe violations', async () => {
    stub();
    const { view } = show(MANY);
    await screen.findByRole('list', { name: 'Proposed changes' });
    expect((await axe(view.container)).violations).toEqual([]);
  });

  it('[REQ-042] ignores a malformed proposal event', () => {
    expect(asProposal({ id: 1 })).toBeNull();
    expect(asProposal(null)).toBeNull();
    expect(asProposal(raw({ steps: [] }))).toBeNull();
    expect(asProposal(raw({ steps: [{ op: 'delete_dashboard' }] }))).toBeNull();
    expect(asProposal(raw({ steps: [{ op: 'change', spec: spec('No widget ID') }] }))).toBeNull();
    expect(asProposal(raw({ status: 'unknown' }))).toBeNull();
  });

  it('[REQ-042] an assistant message with a proposal shows one card, and a later message ends it', async () => {
    stub();
    const message = { role: 'assistant' as const, text: '', steps: [], widgets: [], proposals: [raw()] };
    const view = page(
      <ul>
        <MessageItem busy={false} message={message} />
      </ul>,
    );
    expect(await screen.findAllByRole('button', { name: 'Apply' })).toHaveLength(1);
    view.unmount();
    page(
      <ul>
        <MessageItem busy={false} message={message} superseded />
      </ul>,
    );
    expect(await screen.findByText(/ended without a decision/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Apply' })).not.toBeInTheDocument();
  });

  it('[REQ-040] a conversation that the page reopens shows the proposal card of its saved answer', async () => {
    stub();
    const onOpen = vi.fn();
    page(<ChatPanel sessionId={SESSION} onOpen={onOpen} />);
    expect(await screen.findByRole('heading', { name: 'Changes to Team board' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Open preview' })).toBeInTheDocument();
    await userEvent.setup().click(screen.getByRole('button', { name: 'New conversation' }));
    expect(onOpen).toHaveBeenLastCalledWith(null);
    await userEvent.setup().click(await screen.findByRole('button', { name: 'Build it' }));
    expect(onOpen).toHaveBeenLastCalledWith(SESSION);
  });
});
