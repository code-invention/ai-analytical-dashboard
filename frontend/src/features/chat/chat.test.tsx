import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { axe } from 'jest-axe';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { setCsrfToken } from '@/api/client';
import { ChatPanel } from './ChatPanel';
import { groupSessions } from './SessionList';
import { validateChatSearch } from '@/routes/chat';

const encoder = new TextEncoder();
const frame = (event: object) => encoder.encode(`event: x\ndata: ${JSON.stringify(event)}\n\n`);

const sessions = [
  {
    id: 's1',
    title: 'Utilization last month',
    createdAt: '2026-11-01T10:00:00+00:00',
  },
  { id: 's2', title: '', createdAt: '2026-11-02T10:00:00+00:00' },
];

// The stub answers the session routes; the message route returns the stream the test controls.
function stubApi(
  options: {
    messageStatus?: number;
    queryStatus?: number;
    createStatus?: number;
    history?: { role: string; text: string; sources?: unknown }[];
  } = {},
) {
  let controller!: ReadableStreamDefaultController<Uint8Array>;
  const stream = new ReadableStream<Uint8Array>({
    start: (c) => (controller = c),
  });
  const calls: { path: string; method: string; body?: string }[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string, init: RequestInit = {}) => {
      const method = init.method ?? 'GET';
      calls.push({ path, method, body: typeof init.body === 'string' ? init.body : undefined });
      const json = (body: unknown, status = 200) => ({
        ok: status < 400,
        status,
        json: async () => body,
      });
      if (path === '/api/query')
        return json(
          { results: [{ widgetId: 'chat', columns: [{ name: 'team', type: 'text' }, { name: 'hours', type: 'number' }], rows: [['Alpha', 120]] }] },
          options.queryStatus ?? 200,
        );
      if (path === '/api/chat/sessions' && method === 'GET') return json(sessions);
      if (path === '/api/chat/sessions' && method === 'POST')
        return json({ ...sessions[1], id: 's3' }, options.createStatus ?? 201);
      if (path.endsWith('/messages')) {
        const status = options.messageStatus ?? 200;
        return { ok: status < 400, status, body: status < 400 ? stream : null };
      }
      if (path.startsWith('/api/chat/sessions/'))
        return json({ session: sessions[0], messages: options.history ?? [] });
      return json({}, 404);
    }),
  );
  return { controller: () => controller, calls };
}

async function openSession(
  user: ReturnType<typeof userEvent.setup>,
  name = 'Utilization last month',
  dashboardId?: string,
) {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <ChatPanel dashboardId={dashboardId} />
    </QueryClientProvider>,
  );
  await user.click(await screen.findByRole('button', { name }));
  return screen.findByRole('textbox', { name: 'Your question' });
}

beforeEach(() => setCsrfToken('test-token'));
afterEach(() => vi.unstubAllGlobals());

const ID = '11111111-1111-4111-8111-111111111111';
const messageBody = (api: ReturnType<typeof stubApi>) =>
  JSON.parse(api.calls.find((c) => c.path.endsWith('/messages'))!.body!) as Record<string, unknown>;

describe('chat panel', () => {
  it('[REQ-042] sends the dashboard ID with the message when the chat was opened from a dashboard', async () => {
    const api = stubApi();
    const user = userEvent.setup();
    const input = await openSession(user, undefined, ID);
    await user.type(input, 'Add a KPI{Enter}');
    await waitFor(() => expect(api.calls.some((c) => c.path.endsWith('/messages'))).toBe(true));
    expect(messageBody(api)).toEqual({ text: 'Add a KPI', dashboardId: ID });
  });

  it('[REQ-035] sends only the text when the chat has no dashboard', async () => {
    const api = stubApi();
    const user = userEvent.setup();
    const input = await openSession(user);
    await user.type(input, 'Hello{Enter}');
    await waitFor(() => expect(api.calls.some((c) => c.path.endsWith('/messages'))).toBe(true));
    expect(messageBody(api)).toEqual({ text: 'Hello' });
  });

  it('[REQ-035] shows streamed text before the done event arrives', async () => {
    const api = stubApi();
    const user = userEvent.setup();
    const input = await openSession(user);
    await user.type(input, 'How busy was the team?');
    await user.click(screen.getByRole('button', { name: 'Send message' }));

    api.controller().enqueue(frame({ event: 'status', text: 'run_curated_sql' }));
    expect(await screen.findByText('run_curated_sql')).toBeInTheDocument();
    api.controller().enqueue(frame({ event: 'token', text: 'Utilization was ' }));
    api.controller().enqueue(frame({ event: 'token', text: '82 percent.' }));
    expect(await screen.findByText('Utilization was 82 percent.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Send message' })).toBeDisabled(); // still streaming

    api.controller().enqueue(frame({ event: 'done' }));
    api.controller().close();
    expect(await screen.findByRole('textbox', { name: 'Your question' })).toHaveFocus();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('[REQ-035] fetches the data of a widget event and renders it with the widget renderer', async () => {
    const api = stubApi();
    const user = userEvent.setup();
    const input = await openSession(user);
    await user.type(input, 'Show hours{Enter}');
    api.controller().enqueue(
      frame({
        event: 'widget',
        widget: {
          id: 'c0',
          sessionId: 's1',
          spec: { spec_version: 1, type: 'table', title: 'Hours by team', query: { metric: 'billable_hours' } },
          sql: null,
        },
      }),
    );
    expect(await screen.findByRole('heading', { name: 'Hours by team' })).toBeInTheDocument();
    expect(screen.getByRole('table')).toHaveTextContent('Alpha');
    // The API sends each column as an object; the header shows its name as a label.
    expect(screen.getByRole('columnheader', { name: 'Hours' })).toBeInTheDocument();
    api.controller().enqueue(frame({ event: 'done' }));
    api.controller().close();
    expect(api.calls.find((c) => c.path === '/api/query')).toBeDefined();
  });

  it('[REQ-036] shows the sources of a sources event under the answer', async () => {
    const api = stubApi();
    const user = userEvent.setup();
    const input = await openSession(user);
    await user.type(input, 'Utilization{Enter}');
    api
      .controller()
      .enqueue(frame({ event: 'sources', sources: { metrics: [{ key: 'utilization' }] } }));
    expect(await screen.findByText('utilization')).toBeInTheDocument();
    api.controller().enqueue(frame({ event: 'done' }));
    api.controller().close();
  });

  it('[REQ-035] shows a message for an invalid widget spec and when the data fails to load', async () => {
    const api = stubApi({ queryStatus: 500 });
    const user = userEvent.setup();
    const input = await openSession(user);
    await user.type(input, 'Show hours{Enter}');
    api.controller().enqueue(frame({ event: 'widget', widget: { type: 'pie' } }));
    expect(await screen.findByText('The answer contained a chart that could not be shown.')).toBeInTheDocument();
    const spec = { spec_version: 1, type: 'bar', title: 'Hours', query: {} };
    api.controller().enqueue(frame({ event: 'widget', widget: { id: 'c1', sessionId: 's1', spec, sql: null } }));
    expect(await screen.findByText('The chart data could not be loaded.')).toBeInTheDocument();
    api.controller().enqueue(frame({ event: 'done' }));
    api.controller().close();
  });

  it('[REQ-040] refreshes the session list when an answer finishes', async () => {
    const api = stubApi();
    const user = userEvent.setup();
    const input = await openSession(user);
    const lists = () => api.calls.filter((c) => c.path === '/api/chat/sessions' && c.method === 'GET').length;
    const before = lists();
    await user.type(input, 'Question{Enter}');
    api.controller().enqueue(frame({ event: 'done' }));
    api.controller().close();
    await waitFor(() => expect(lists()).toBeGreaterThan(before));
  });

  it('[REQ-072] shows the stop message of an error event', async () => {
    const api = stubApi();
    const user = userEvent.setup();
    const input = await openSession(user);
    await user.type(input, 'Slow question{Enter}');
    api.controller().enqueue(
      frame({
        event: 'error',
        text: 'The answer took too long and was stopped.',
      }),
    );
    api.controller().enqueue(frame({ event: 'done' }));
    api.controller().close();
    expect(await screen.findByRole('alert')).toHaveTextContent('The answer took too long and was stopped.');
    await waitFor(() => expect(input).toBeEnabled());
  });

  it('[REQ-072] tells the user when the stream ends without a done event', async () => {
    const api = stubApi();
    const user = userEvent.setup();
    const input = await openSession(user);
    await user.type(input, 'Question{Enter}');
    api.controller().close();
    expect(await screen.findByRole('alert')).toHaveTextContent('The answer stopped before it was complete');
  });

  it.each([
    [429, 'The monthly AI limit is reached'],
    [503, 'The AI assistant is not available'],
    [500, 'The question could not be sent'],
  ])('[REQ-072] shows a clear message for HTTP %i', async (status, message) => {
    stubApi({ messageStatus: status });
    const user = userEvent.setup();
    const input = await openSession(user);
    await user.type(input, 'Question{Enter}');
    expect(await screen.findByRole('alert')).toHaveTextContent(message);
  });

  it('[REQ-040] lists the sessions and continues an old one with its history', async () => {
    stubApi({
      history: [
        { role: 'user', text: 'Earlier question' },
        { role: 'assistant', text: 'Earlier answer' },
      ],
    });
    const user = userEvent.setup();
    await openSession(user);
    expect(await screen.findByText('Earlier question')).toBeInTheDocument();
    expect(screen.getByText('Earlier answer')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Utilization last month' })).toHaveAttribute('aria-current', 'true');
  });

  it('[REQ-036] shows the sources of a reopened answer, and none for an answer without a tool', async () => {
    stubApi({
      history: [
        { role: 'user', text: 'Utilization?' },
        {
          role: 'assistant',
          text: 'Utilization is 70%.',
          sources: { metrics: [{ key: 'utilization' }], toolCalls: ['get_metric'] },
        },
        { role: 'user', text: 'Thanks' },
        { role: 'assistant', text: 'You are welcome.' },
      ],
    });
    const user = userEvent.setup();
    await openSession(user);
    expect(await screen.findByText('utilization')).toBeInTheDocument();
    expect(screen.getAllByText('Sources')).toHaveLength(1);
  });

  const openPanel = () =>
    render(
      <QueryClientProvider client={new QueryClient()}>
        <ChatPanel />
      </QueryClientProvider>,
    );
  const posts = (api: ReturnType<typeof stubApi>) => api.calls.filter((c) => c.method === 'POST').map((c) => c.path);

  it('[REQ-040] opens on a new conversation with the welcome text and the question box', async () => {
    const api = stubApi();
    openPanel();
    expect(screen.getByRole('heading', { level: 2, name: 'New conversation' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Ask about your data' })).toBeInTheDocument();
    expect(screen.getByRole('textbox', { name: 'Your question' })).toHaveAttribute(
      'placeholder',
      'Ask a question about your data',
    );
    expect(await screen.findByRole('button', { name: 'Utilization last month' })).toBeInTheDocument();
    expect(posts(api)).toEqual([]); // no session on the server before the first question
  });

  it('[REQ-040] starts the session when the user sends the first question, and names it after the question', async () => {
    const api = stubApi();
    const user = userEvent.setup();
    openPanel();
    await user.type(screen.getByRole('textbox', { name: 'Your question' }), 'Hours per team?{Enter}');
    await waitFor(() => expect(posts(api)).toEqual(['/api/chat/sessions', '/api/chat/sessions/s3/messages']));
    expect(await screen.findByRole('heading', { level: 2, name: 'Hours per team?' })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'Ask about your data' })).not.toBeInTheDocument();
    api.controller().enqueue(frame({ event: 'token', text: 'Alpha leads.' }));
    expect(await screen.findByText('Alpha leads.')).toBeInTheDocument();
    api.controller().enqueue(frame({ event: 'done' }));
    api.controller().close();

    // A second question goes to the same session.
    const input = screen.getByRole('textbox', { name: 'Your question' });
    await waitFor(() => expect(screen.getByRole('button', { name: 'Send message' })).toBeDisabled());
    await user.type(input, 'And per person?{Enter}');
    await waitFor(() =>
      expect(posts(api)).toEqual([
        '/api/chat/sessions',
        '/api/chat/sessions/s3/messages',
        '/api/chat/sessions/s3/messages',
      ]),
    );
  });

  it('[REQ-040] the New conversation button opens an empty conversation and starts no session', async () => {
    const api = stubApi({ history: [{ role: 'user', text: 'Earlier question' }] });
    const user = userEvent.setup();
    await openSession(user);
    expect(await screen.findByText('Earlier question')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'New conversation' }));
    expect(screen.queryByText('Earlier question')).not.toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Ask about your data' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Utilization last month' })).not.toHaveAttribute('aria-current');
    expect(posts(api)).toEqual([]);
  });

  it('[REQ-040] leaves a session without a title out of the list: it holds no message', async () => {
    stubApi();
    openPanel();
    await screen.findByRole('button', { name: 'Utilization last month' });
    const list = screen.getByRole('navigation', { name: 'Chat sessions' });
    expect(within(list).getAllByRole('listitem')).toHaveLength(1);
    expect(within(list).getAllByRole('button', { name: 'New conversation' })).toHaveLength(1); // the button only
  });

  it('[REQ-040] shows an error under the question when the session cannot start, and tries again on the next send', async () => {
    const api = stubApi({ createStatus: 500 });
    const user = userEvent.setup();
    openPanel();
    const input = screen.getByRole('textbox', { name: 'Your question' });
    await user.type(input, 'Hours?{Enter}');
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not start a chat. Try again.');
    expect(screen.getByText('Hours?')).toBeInTheDocument();
    expect(posts(api)).toEqual(['/api/chat/sessions']);
    await user.type(input, 'Again{Enter}');
    await waitFor(() => expect(posts(api)).toEqual(['/api/chat/sessions', '/api/chat/sessions']));
  });

  it('[REQ-040] shows a message when the list cannot load', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => ({ ok: false, status: 500, json: async () => ({}) })),
    );
    openPanel();
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not load your chats.');
    vi.unstubAllGlobals();
  });

  it('[REQ-040] shows a message when a conversation cannot load', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (path: string) =>
        path === '/api/chat/sessions'
          ? { ok: true, status: 200, json: async () => sessions }
          : { ok: false, status: 500, json: async () => ({}) },
      ),
    );
    const user = userEvent.setup();
    openPanel();
    await user.click(await screen.findByRole('button', { name: 'Utilization last month' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not load this chat.');
    expect(screen.queryByRole('textbox', { name: 'Your question' })).not.toBeInTheDocument();
  });

  it('[REQ-076] sends with the keyboard, keeps Shift+Enter for a new line and has no axe violation', async () => {
    const api = stubApi();
    const user = userEvent.setup();
    const input = await openSession(user);
    await user.type(input, 'line one{Shift>}{Enter}{/Shift}line two');
    expect(input).toHaveValue('line one\nline two');
    expect(screen.getByRole('log', { name: 'Conversation' })).toHaveAttribute('aria-live', 'polite');
    expect((await axe(document.body, { rules: { region: { enabled: false } } })).violations).toEqual([]);
    await user.keyboard('{Enter}');
    await waitFor(() => expect(api.calls.some((c) => c.path.endsWith('/messages'))).toBe(true));
    expect(input).toHaveFocus();
    api.controller().close();
  });
});

describe('chat route search', () => {
  it('[REQ-042] keeps a UUID dashboardId and drops anything else', () => {
    expect(validateChatSearch({ dashboardId: ID })).toEqual({ dashboardId: ID });
    expect(validateChatSearch({ dashboardId: 'nope' })).toEqual({});
    expect(validateChatSearch({})).toEqual({});
  });

  it('[REQ-040] keeps a UUID sessionId, so a link opens the conversation again', () => {
    expect(validateChatSearch({ sessionId: ID, dashboardId: ID })).toEqual({ dashboardId: ID, sessionId: ID });
    expect(validateChatSearch({ sessionId: '1 OR 1=1' })).toEqual({});
  });
});

describe('chat page look', () => {
  it('[REQ-035] groups sessions by Today, Last 7 days and Older', () => {
    const now = new Date(2026, 11, 4, 12);
    const at = (days: number) => new Date(2026, 11, 4 - days, 9).toISOString();
    const groups = groupSessions(
      [
        { id: 'a', title: 'A', createdAt: at(0) },
        { id: 'b', title: 'B', createdAt: at(3) },
        { id: 'c', title: 'C', createdAt: at(30) },
      ],
      now,
    );
    expect(groups.map((g) => [g.label, g.items.map((i) => i.id)])).toEqual([
      ['Today', ['a']],
      ['Last 7 days', ['b']],
      ['Older', ['c']],
    ]);
  });

  it('[REQ-035] shows the user bubble, the AI-generated label and the live step list while streaming', async () => {
    const api = stubApi();
    const user = userEvent.setup();
    const input = await openSession(user);
    await user.type(input, 'Hello{Enter}');
    api.controller().enqueue(frame({ event: 'status', text: 'search_docs' }));
    api.controller().enqueue(frame({ event: 'status', text: 'run_curated_sql' }));
    const steps = await screen.findByRole('list', { name: 'Progress' });
    expect(steps).toHaveAttribute('aria-live', 'polite');
    expect(steps).toHaveTextContent('search_docsdonerun_curated_sqlin progress');
    expect(screen.getByText('AI-generated')).toBeInTheDocument();
    expect(screen.getByText('Hello').closest('li')).toHaveClass('justify-end');
    api.controller().close();
  });

  it('[REQ-035] puts a suggestion in the composer and focuses it; the count follows the text', async () => {
    stubApi();
    const user = userEvent.setup();
    const input = await openSession(user);
    await user.click(screen.getByRole('button', { name: 'Who is absent next week?' }));
    expect(input).toHaveValue('Who is absent next week?');
    expect(input).toHaveFocus();
    expect(screen.getByText('24 / 4000')).toBeInTheDocument();
    expect(input).toHaveAttribute('maxlength', '4000');
    expect(screen.getByText(/AI can make mistakes/)).toBeInTheDocument();
  });

  it('[REQ-035] shows the dashboard context line in the header', async () => {
    stubApi();
    await openSession(userEvent.setup(), undefined, ID);
    expect(screen.getByRole('heading', { name: 'Utilization last month' })).toBeInTheDocument();
    expect(screen.getByText(/About dashboard/)).toBeInTheDocument();
  });
});
