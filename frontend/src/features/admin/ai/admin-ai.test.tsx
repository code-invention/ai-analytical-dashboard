import { render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { afterEach, beforeAll, expect, it, vi } from 'vitest';
import { makeRouter } from '@/router';
import { auditQuery, emptyFilters } from './api';
import { fillPeriods, niceMax } from './periods';
import { warmUpApp } from '@/test-warmup';

warmUpApp('/admin/ai', () => fakeApi(), () => screen.findByRole('table', { name: 'Audit log entries' }, { timeout: 50_000 }));

// jsdom has no showModal and close.
beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function showModal() {
    this.setAttribute('open', '');
  };
  HTMLDialogElement.prototype.close = function close() {
    this.removeAttribute('open');
  };
});
afterEach(() => vi.unstubAllGlobals());

// Synthetic data only (ADR-008).
const QUESTION = 'How many hours did the Example team book?';
const STEPS = [
  { step: 'question', tool: null, content: QUESTION },
  { step: 'tool_call', tool: 'run_query', content: null },
  { step: 'model_call', tool: 'gpt-example-1', content: null, tokensIn: 1200, tokensOut: 340, costUsd: 0.0123 },
  { step: 'admin_change', tool: 'connector.paused', content: 'source=moco' },
];
const entry = (n: number, extra: object = {}) => ({
  id: `00000000-0000-4000-8000-00000000000${n}`,
  at: `2026-12-0${n}T09:00:00Z`,
  userId: `user-${n}`,
  userName: n === 1 ? 'Ada Example' : 'Grace Example',
  tokensIn: 0,
  tokensOut: 0,
  costUsd: 0,
  durationMs: 850,
  status: n === 2 ? 'failed' : 'ok',
  ...STEPS[n - 1],
  ...extra,
});

// The chart shows the days before today: the fixtures follow the clock.
const today = new Date();
const day = (back: number) => new Date(Date.UTC(today.getUTCFullYear(), today.getUTCMonth(), today.getUTCDate() - back)).toISOString().slice(0, 10);
const thisMonth = new Date(Date.UTC(today.getUTCFullYear(), today.getUTCMonth(), 1)).toISOString().slice(0, 10);

interface Opts {
  roles?: string[];
  audit?: (url: URL) => Response | Promise<Response>;
  usage?: (url: URL) => Response | Promise<Response>;
  put?: (body: unknown) => Response;
  filters?: () => Response;
}

const filterValues = {
  users: [
    { id: 'user-1', name: 'Ada Example' },
    { id: 'user-2', name: 'Grace Example' },
    { id: 'user-9', name: null },
  ],
  tools: [
    { step: 'admin_change', name: 'connector.paused' },
    { step: 'tool_call', name: 'run_query' },
  ],
};

function fakeApi(opts: Opts = {}) {
  const fetchMock = vi.fn(async (path: string, init?: RequestInit) => {
    const url = new URL(path, 'http://x');
    const roles = opts.roles ?? ['admin', 'management'];
    if (url.pathname === '/api/me')
      return Response.json({ userId: 'u1', activeTenant: { id: 't', name: 'T' }, roles, tenants: [{ id: 't', name: 'T', roles }] });
    if (url.pathname === '/api/freshness') return Response.json([]);
    if (url.pathname === '/api/auth/csrf') return Response.json({ token: 'x' });
    if (url.pathname === '/api/admin/audit/filters') return opts.filters?.() ?? Response.json(filterValues);
    if (url.pathname === '/api/admin/audit') return opts.audit?.(url) ?? Response.json({ items: [entry(1), entry(2)], nextCursor: null });
    if (url.pathname === '/api/admin/ai-usage') return opts.usage?.(url) ?? Response.json(usage(0.4));
    if (url.pathname === '/api/admin/ai-caps' && init?.method === 'PUT') return opts.put?.(JSON.parse(String(init.body))) ?? Response.json({});
    return new Response(null, { status: 404 });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

const usage = (share: number | null, caps: { monthlyTokenCap: number | null; monthlyCostCapUsd: number | null } = { monthlyTokenCap: 100000, monthlyCostCapUsd: 5 }) => ({
  granularity: 'day',
  buckets: [
    { date: day(1), tokens: 9000, costUsd: 0.25 },
    { date: day(0), tokens: 12000, costUsd: 0.5 },
  ],
  monthToDate: {
    tokens: 21000,
    costUsd: 0.75,
    ...caps,
    shareOfTokenCap: caps.monthlyTokenCap === null ? null : share,
    shareOfCostCap: caps.monthlyCostCapUsd === null ? null : 0.15,
  },
});

function renderPage() {
  const router = makeRouter(createMemoryHistory({ initialEntries: ['/admin/ai'] }));
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

const auditCalls = (f: ReturnType<typeof fakeApi>) =>
  f.mock.calls.map(([p]) => new URL(String(p), 'http://x')).filter((u) => u.pathname === '/api/admin/audit');
const puts = (f: ReturnType<typeof fakeApi>) => f.mock.calls.filter(([, init]) => init?.method === 'PUT');
const auditTable = () => screen.findByRole('table', { name: 'Audit log entries' });

it('[REQ-056] [REQ-059] [REQ-060] one page holds the usage, the caps and the audit log, and has no axe violation', async () => {
  fakeApi();
  const { container } = renderPage();
  expect(await screen.findByRole('heading', { level: 1, name: 'AI usage and audit' })).toBeInTheDocument();
  expect(await auditTable()).toBeInTheDocument();
  expect(await screen.findByRole('heading', { level: 2, name: 'Usage over time' })).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Edit caps' })).toBeInTheDocument();
  // One menu item replaces the three old pages.
  const menu = screen.getByRole('navigation', { name: /main/i });
  expect(within(menu).getByRole('link', { name: 'AI usage and audit' })).toHaveAttribute('aria-current', 'page');
  for (const old of ['Audit log', 'AI usage', 'AI caps']) expect(within(menu).queryByRole('link', { name: old })).toBeNull();
  expect((await axe(container)).violations).toEqual([]);
});

it('[REQ-056] the audit list shows names and words, not IDs and technical step names', async () => {
  fakeApi({ audit: () => Response.json({ items: [entry(1), entry(2), entry(3), entry(4), entry(1, { id: 'x', userName: null })], nextCursor: null }) });
  renderPage();
  const table = await auditTable();
  expect(table).not.toHaveTextContent('user-1');
  expect(table).not.toHaveTextContent('admin_change');
  const rows = within(table).getAllByRole('row').slice(1);
  expect(rows[0]).toHaveTextContent('Ada Example');
  expect(rows[0]).toHaveTextContent(`Question${QUESTION}`);
  expect(rows[1]).toHaveTextContent('Tool callrun_query');
  expect(rows[1]).toHaveTextContent('Failed');
  expect(rows[2]).toHaveTextContent('AI model callgpt-example-1');
  expect(rows[2]).toHaveTextContent('1,540');
  expect(rows[3]).toHaveTextContent('Admin changeSync paused');
  expect(rows[3]).toHaveTextContent('Succeeded');
  expect(rows[4]).toHaveTextContent('Unknown user');
});

it('[REQ-056] a filter applies at once, with the user, the step, the tool and a date with a time zone', async () => {
  const f = fakeApi({
    audit: (url) => Response.json({ items: url.searchParams.get('userId') === 'user-2' ? [entry(2)] : [entry(1), entry(2)], nextCursor: null }),
  });
  renderPage();
  await auditTable();
  const user = userEvent.setup();
  expect(screen.queryByRole('button', { name: 'Clear filters' })).toBeNull();
  // The lists hold names and words. A user without an account shows the start of the ID, so that two of them differ.
  expect(within(screen.getByLabelText('User')).getAllByRole('option').map((o) => o.textContent)).toEqual([
    'All users',
    'Ada Example',
    'Grace Example',
    'Unknown user (user-9)',
  ]);
  expect(within(screen.getByLabelText('Activity')).getByRole('option', { name: 'Sync paused' })).toHaveValue('admin_change|connector.paused');
  expect(within(screen.getByLabelText('Activity')).getByRole('option', { name: 'All tool calls' })).toHaveValue('tool_call');

  await user.selectOptions(screen.getByLabelText('User'), 'user-2');
  await waitFor(() => expect(screen.getAllByRole('row')).toHaveLength(2));
  await user.selectOptions(screen.getByLabelText('Activity'), 'tool_call|run_query');
  await user.type(screen.getByLabelText('From'), '2026-12-01');
  await waitFor(() => expect(auditCalls(f).at(-1)!.searchParams.get('from')).toMatch(/Z$/));
  const last = auditCalls(f).at(-1)!.searchParams;
  expect(last.get('userId')).toBe('user-2');
  expect(last.get('step')).toBe('tool_call');
  expect(last.get('tool')).toBe('run_query');

  await user.click(screen.getByRole('button', { name: 'Clear filters' }));
  await waitFor(() => expect(screen.getAllByRole('row')).toHaveLength(3));
  expect(screen.getByLabelText('User')).toHaveValue('');
  expect(auditCalls(f).at(-1)!.searchParams.has('step')).toBe(false);
});

it('[REQ-056] a failed load of the filter lists shows a note, and "Retry" loads them', async () => {
  let fail = true;
  fakeApi({ filters: () => (fail ? new Response(null, { status: 500 }) : Response.json(filterValues)) });
  renderPage();
  expect(await screen.findByText('Could not load the filter lists.')).toBeInTheDocument();
  // The log itself does not depend on the lists.
  expect(await auditTable()).toBeInTheDocument();
  fail = false;
  await userEvent.click(within(screen.getByRole('group', { name: 'Filter the audit log' })).getByRole('button', { name: 'Retry' }));
  expect(await within(screen.getByLabelText('User')).findByRole('option', { name: 'Ada Example' })).toBeInTheDocument();
  expect(screen.queryByText('Could not load the filter lists.')).toBeNull();
});

it('[REQ-056] the filter query sends a step alone, an end of day with a time zone and the cursor', () => {
  const q = new URL(auditQuery({ ...emptyFilters, activity: 'question', to: '2026-12-02' }, 'abc'), 'http://x').searchParams;
  expect(q.get('step')).toBe('question');
  expect(q.has('tool')).toBe(false);
  expect(q.get('to')).toMatch(/^\d{4}-\d\d-\d\dT.*Z$/);
  expect(q.get('cursor')).toBe('abc');
});

it('[REQ-056] Load more fetches the next page with the cursor', async () => {
  const f = fakeApi({
    audit: (url) =>
      url.searchParams.get('cursor') === 'c1'
        ? Response.json({ items: [entry(3)], nextCursor: null })
        : Response.json({ items: [entry(1), entry(2)], nextCursor: 'c1' }),
  });
  renderPage();
  const user = userEvent.setup();
  await user.click(await screen.findByRole('button', { name: 'Load more' }));
  await waitFor(() => expect(within(screen.getByRole('table', { name: 'Audit log entries' })).getAllByRole('row')).toHaveLength(4));
  expect(screen.queryByRole('button', { name: 'Load more' })).toBeNull();
  expect(auditCalls(f).at(-1)!.searchParams.get('cursor')).toBe('c1');
});

it('[REQ-056] an entry opens in a dialog with its content and the user ID, and closes again', async () => {
  fakeApi();
  const { container } = renderPage();
  const user = userEvent.setup();
  await user.click(await screen.findByRole('button', { name: /^Open Question entry from/ }));
  const dialog = screen.getByRole('dialog', { name: 'Question' });
  expect(within(dialog).getByText(QUESTION)).toBeInTheDocument();
  expect(within(dialog).getByText('Ada Example')).toBeInTheDocument();
  // The Share dialog of a dashboard asks for the ID.
  expect(within(dialog).getByText('User ID').nextElementSibling).toHaveTextContent('user-1');
  // A question has no tokens: the dialog shows no empty figures.
  expect(within(dialog).queryByText('Tokens in')).toBeNull();
  expect(within(dialog).getByText('Duration').nextElementSibling).toHaveTextContent('850 ms');
  expect((await axe(container)).violations).toEqual([]);
  await user.click(within(dialog).getAllByRole('button', { name: 'Close' }).at(-1)!);
  expect(screen.queryByRole('dialog')).toBeNull();
});

it('[REQ-055] [REQ-056] a model call shows its tokens and cost, an admin change its name in words; a click on the row opens it', async () => {
  fakeApi({ audit: () => Response.json({ items: [entry(3), entry(4)], nextCursor: null }) });
  renderPage();
  const user = userEvent.setup();
  await user.click(await screen.findByText('AI model call'));
  const model = screen.getByRole('dialog', { name: 'AI model call' });
  expect(within(model).getByText('Model').nextElementSibling).toHaveTextContent('gpt-example-1');
  expect(within(model).getByText('Tokens in').nextElementSibling).toHaveTextContent('1,200');
  expect(within(model).getByText('Tokens out').nextElementSibling).toHaveTextContent('340');
  expect(within(model).getByText('Cost').nextElementSibling).toHaveTextContent('$0.0123');
  await user.keyboard('{Escape}');
  await user.click(screen.getByRole('button', { name: /^Open Admin change entry from/ }));
  const change = screen.getByRole('dialog', { name: 'Admin change' });
  expect(within(change).getByText('Change').nextElementSibling).toHaveTextContent('Sync paused');
  expect(within(change).getByText('source=moco')).toBeInTheDocument();
});

it('[REQ-056] without content, an Admin learns which role is needed and a Management Admin that nothing is stored', async () => {
  fakeApi({ roles: ['admin'], audit: () => Response.json({ items: [entry(1, { content: null })], nextCursor: null }) });
  const first = renderPage();
  const user = userEvent.setup();
  await user.click(await screen.findByRole('button', { name: /^Open Question entry/ }));
  expect(screen.getByText('You need the Management role to see the content.')).toBeInTheDocument();
  first.unmount();
  fakeApi({ audit: () => Response.json({ items: [entry(1, { content: null })], nextCursor: null }) });
  renderPage();
  await user.click(await screen.findByRole('button', { name: /^Open Question entry/ }));
  expect(screen.getByText('No content is stored for this entry.')).toBeInTheDocument();
});

it('[REQ-056] the audit log shows the empty, the no-match and the error states, and a non-Admin is refused', async () => {
  fakeApi({ audit: () => Response.json({ items: [], nextCursor: null }) });
  const first = renderPage();
  expect(await screen.findByText('No entries yet')).toBeInTheDocument();
  await userEvent.selectOptions(screen.getByLabelText('Activity'), 'question');
  expect(await screen.findByText('No entries match')).toBeInTheDocument();
  first.unmount();
  fakeApi({ audit: () => new Response(null, { status: 500 }) });
  const second = renderPage();
  expect(await screen.findByText('Could not load the audit log.')).toBeInTheDocument();
  // The usage part does not depend on the log.
  expect(await screen.findByText('Tokens this month')).toBeInTheDocument();
  second.unmount();
  const f = fakeApi({ roles: ['management'] });
  renderPage();
  expect(await screen.findByText('Only Admins can open this page.')).toBeInTheDocument();
  expect(f.mock.calls.some(([p]) => String(p).startsWith('/api/admin/'))).toBe(false);
});

it('[REQ-056] [REQ-059] "Retry" loads the usage and the log again after an error', async () => {
  let fail = true;
  const answer = (body: object) => (fail ? new Response(null, { status: 500 }) : Response.json(body));
  fakeApi({ usage: () => answer(usage(0.4)), audit: () => answer({ items: [entry(1)], nextCursor: null }) });
  renderPage();
  const user = userEvent.setup();
  expect(await screen.findByText('Could not load the AI usage.')).toBeInTheDocument();
  expect(await screen.findByText('Could not load the audit log.')).toBeInTheDocument();
  fail = false;
  for (const retry of screen.getAllByRole('button', { name: 'Retry' })) await user.click(retry);
  expect(await screen.findByText('Tokens this month')).toBeInTheDocument();
  expect(await auditTable()).toBeInTheDocument();
});

it('[REQ-056] a next page that fails shows an error, and "Retry" loads it', async () => {
  let fail = true;
  fakeApi({
    audit: (url) => {
      if (url.searchParams.get('cursor') !== 'c1') return Response.json({ items: [entry(1), entry(2)], nextCursor: 'c1' });
      return fail ? new Response(null, { status: 500 }) : Response.json({ items: [entry(3)], nextCursor: null });
    },
  });
  renderPage();
  const user = userEvent.setup();
  await user.click(await screen.findByRole('button', { name: 'Load more' }));
  expect(await screen.findByText('Could not load the audit log.')).toBeInTheDocument();
  // The loaded entries stay.
  expect(within(screen.getByRole('table', { name: 'Audit log entries' })).getAllByRole('row')).toHaveLength(3);
  fail = false;
  await user.click(screen.getByRole('button', { name: 'Retry' }));
  await waitFor(() => expect(within(screen.getByRole('table', { name: 'Audit log entries' })).getAllByRole('row')).toHaveLength(4));
});

it('[REQ-056] [REQ-059] the page shows a loading state for the usage and for the log', async () => {
  fakeApi({ audit: () => new Promise<Response>(() => {}), usage: () => new Promise<Response>(() => {}) });
  renderPage();
  await waitFor(() => expect(screen.getAllByRole('status').length).toBeGreaterThanOrEqual(2));
  expect(screen.queryByRole('button', { name: 'Edit caps' })).toBeNull();
});

it('[REQ-059] the usage shows the month against the caps, a bar per day and the numbers per day', async () => {
  fakeApi();
  renderPage();
  expect(await screen.findByText('Tokens this month')).toBeInTheDocument();
  expect(screen.getByText('21,000')).toBeInTheDocument();
  expect(screen.getByText('40% of the cap of 100,000')).toBeInTheDocument();
  expect(screen.getByText('15% of the cap of $5.00')).toBeInTheDocument();
  expect(screen.getByRole('progressbar', { name: 'Tokens this month' })).toHaveAttribute('aria-valuenow', '40');
  expect(screen.queryByText('Near the cap')).toBeNull();
  // The chart names its total and its highest value for a screen reader.
  expect(screen.getByRole('img', { name: /^Tokens per day\. Total: 21,000\. Highest: 12,000 on / })).toBeInTheDocument();
  const bars = screen.getAllByTestId('usage-bar');
  expect(bars).toHaveLength(30);
  expect(bars.filter((b) => b.style.height !== '0%')).toHaveLength(2);
  expect(bars.at(-1)).toHaveStyle({ height: '60%' });

  const user = userEvent.setup();
  expect(screen.queryByRole('table', { name: 'AI usage per day' })).toBeNull();
  await user.click(screen.getByRole('button', { name: 'Show the numbers' }));
  const table = screen.getByRole('table', { name: 'AI usage per day' });
  expect(within(table).getAllByRole('rowheader')).toHaveLength(2);
  expect(within(table).getByText('12,000').closest('tr')).toHaveTextContent('$0.50');
  expect(screen.getByRole('button', { name: 'Hide the numbers' })).toHaveAttribute('aria-expanded', 'true');
});

it('[REQ-059] the chart switches to the cost and to months, and a bar shows its values on hover', async () => {
  const f = fakeApi({
    usage: (url) =>
      url.searchParams.get('granularity') === 'month'
        ? Response.json({ ...usage(0.4), granularity: 'month', buckets: [{ date: thisMonth, tokens: 21000, costUsd: 0.75 }] })
        : Response.json(usage(0.4)),
  });
  renderPage();
  const user = userEvent.setup();
  await screen.findByRole('img', { name: /^Tokens per day/ });
  await user.hover(screen.getAllByTestId('usage-bar').at(-1)!.parentElement!);
  expect(screen.getByText('12,000 tokens · $0.50')).toBeInTheDocument();

  await user.click(screen.getByRole('button', { name: 'Cost' }));
  expect(screen.getByRole('img', { name: /^Cost per day\. Total: \$0\.75\. Highest: \$0\.50 on / })).toBeInTheDocument();

  await user.click(screen.getByRole('button', { name: 'Month' }));
  expect(await screen.findByRole('img', { name: /^Cost per month\. Total: \$0\.75\./ })).toBeInTheDocument();
  expect(screen.getAllByTestId('usage-bar')).toHaveLength(12);
  expect(screen.getByText('The last 12 months, in UTC.')).toBeInTheDocument();
  expect(f.mock.calls.some(([p]) => String(p).includes('granularity=month'))).toBe(true);
});

it('[REQ-059] [REQ-060] at 85% the page warns in words and at 100% it says that the cap is reached', async () => {
  fakeApi({ usage: () => Response.json(usage(0.85)) });
  const first = renderPage();
  expect(await screen.findByText('AI use is at 80% of a monthly cap or more.')).toBeInTheDocument();
  expect(screen.getByText('Near the cap')).toBeInTheDocument();
  expect(screen.getByRole('progressbar', { name: 'Tokens this month' })).toHaveAttribute('aria-valuenow', '85');
  first.unmount();
  fakeApi({ usage: () => Response.json(usage(1.2)) });
  renderPage();
  expect(await screen.findByText('A monthly cap is reached.')).toBeInTheDocument();
  expect(screen.getByText('Cap reached')).toBeInTheDocument();
  expect(screen.getByRole('progressbar', { name: 'Tokens this month' })).toHaveAttribute('aria-valuenow', '100');
});

it('[REQ-059] usage without caps says so, and shows the empty and the error states', async () => {
  fakeApi({ usage: () => Response.json(usage(null, { monthlyTokenCap: null, monthlyCostCapUsd: null })) });
  const first = renderPage();
  expect(await screen.findAllByText('No cap set')).toHaveLength(2);
  expect(screen.queryByRole('progressbar')).toBeNull();
  first.unmount();
  fakeApi({ usage: () => Response.json({ ...usage(0.4), buckets: [] }) });
  const second = renderPage();
  expect(await screen.findByText('No AI use yet')).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Show the numbers' })).toBeNull();
  second.unmount();
  fakeApi({ usage: () => new Response(null, { status: 500 }) });
  renderPage();
  expect(await screen.findByText('Could not load the AI usage.')).toBeInTheDocument();
  // Without the usage answer the dialog has no saved caps to start from.
  expect(screen.queryByRole('button', { name: 'Edit caps' })).toBeNull();
  expect(await auditTable()).toBeInTheDocument();
});

it('[REQ-059] the chart fills the periods without use and takes a round top value', () => {
  const now = new Date('2026-12-16T10:00:00Z');
  const days = fillPeriods([{ date: '2026-12-15', tokens: 5, costUsd: 1 }], 'day', now);
  expect(days).toHaveLength(30);
  expect(days[0]).toEqual({ date: '2026-11-17', tokens: 0, costUsd: 0 });
  expect(days.at(-2)).toEqual({ date: '2026-12-15', tokens: 5, costUsd: 1 });
  expect(days.at(-1)?.date).toBe('2026-12-16');
  const months = fillPeriods([{ date: '2026-12-01', tokens: 7, costUsd: 2 }], 'month', now);
  expect(months.map((m) => m.date)).toEqual(expect.arrayContaining(['2026-01-01', '2026-12-01']));
  expect(months).toHaveLength(12);
  expect(months.at(-1)?.tokens).toBe(7);
  expect([0, 0.34, 1, 41000, 52480, 100000].map(niceMax)).toEqual([1, 0.5, 1, 50000, 100000, 100000]);
  // The server can be one day ahead of the clock of the browser: its newest bucket stays in the chart.
  const ahead = fillPeriods([{ date: '2026-12-17', tokens: 3, costUsd: 0 }], 'day', now);
  expect(ahead).toHaveLength(30);
  expect(ahead.at(-1)).toEqual({ date: '2026-12-17', tokens: 3, costUsd: 0 });
});

it('[REQ-059] [REQ-076] the chart text names no highest period when the measure has no value', async () => {
  fakeApi({ usage: () => Response.json({ ...usage(0.4), buckets: [{ date: day(0), tokens: 500, costUsd: 0 }] }) });
  renderPage();
  expect(await screen.findByRole('img', { name: /^Tokens per day\. Total: 500\. Highest: 500 on / })).toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'Cost' }));
  expect(screen.getByRole('img', { name: 'Cost per day. Total: $0.00.' })).toBeInTheDocument();
});

it('[REQ-060] "Edit caps" opens the saved caps; a save sends them with the CSRF token and the page shows them', async () => {
  let saved: { monthlyTokenCap: number | null; monthlyCostCapUsd: number | null } = { monthlyTokenCap: 100000, monthlyCostCapUsd: 5 };
  const f = fakeApi({
    usage: () => Response.json(usage(0.4, saved)),
    put: (body) => {
      saved = body as typeof saved;
      return Response.json(body);
    },
  });
  const { container } = renderPage();
  const user = userEvent.setup();
  await user.click(await screen.findByRole('button', { name: 'Edit caps' }));
  const dialog = screen.getByRole('dialog', { name: 'Monthly caps' });
  const tokens = within(dialog).getByLabelText('Monthly token cap');
  expect(tokens).toHaveValue('100000');
  expect(within(dialog).getByLabelText('Monthly cost cap (USD)')).toHaveValue('5');
  expect((await axe(container)).violations).toEqual([]);
  await user.clear(tokens);
  await user.type(tokens, '250000');
  await user.clear(within(dialog).getByLabelText('Monthly cost cap (USD)'));
  await user.click(within(dialog).getByRole('button', { name: 'Save caps' }));
  expect(await screen.findByText('Caps saved. They apply from the next question.')).toBeInTheDocument();
  expect(screen.queryByRole('dialog')).toBeNull();
  const put = puts(f)[0]!;
  expect(JSON.parse(String(put[1]!.body))).toEqual({ monthlyTokenCap: 250000, monthlyCostCapUsd: null });
  expect(new Headers(put[1]!.headers).get('X-CSRF-Token')).toBe('x');
  // The meters follow the saved caps.
  expect(await screen.findByText('40% of the cap of 250,000')).toBeInTheDocument();
  expect(screen.getByText('No cap set')).toBeInTheDocument();
});

it('[REQ-060] a wrong cap is refused in the dialog, and "Cancel" drops the change', async () => {
  const f = fakeApi();
  renderPage();
  const user = userEvent.setup();
  await user.click(await screen.findByRole('button', { name: 'Edit caps' }));
  const cost = screen.getByLabelText('Monthly cost cap (USD)');
  await user.clear(cost);
  await user.type(cost, '5.999');
  await user.clear(screen.getByLabelText('Monthly token cap'));
  await user.type(screen.getByLabelText('Monthly token cap'), '-1');
  await user.click(screen.getByRole('button', { name: 'Save caps' }));
  expect(screen.getByText('Enter an amount above 0 with at most 2 decimals, or leave the field empty.')).toBeInTheDocument();
  expect(screen.getByText('Enter a whole number above 0, or leave the field empty.')).toBeInTheDocument();
  expect(cost).toHaveAttribute('aria-invalid', 'true');
  expect(puts(f)).toHaveLength(0);
  await user.click(screen.getByRole('button', { name: 'Cancel' }));
  expect(screen.queryByRole('dialog')).toBeNull();
  // A new opening starts from the saved caps again.
  await user.click(screen.getByRole('button', { name: 'Edit caps' }));
  expect(screen.getByLabelText('Monthly cost cap (USD)')).toHaveValue('5');
  expect(puts(f)).toHaveLength(0);
});

it('[REQ-060] a 422 and a server error from the save show a message in the dialog and keep the values', async () => {
  let status = 422;
  fakeApi({ put: () => new Response(null, { status }) });
  renderPage();
  const user = userEvent.setup();
  await user.click(await screen.findByRole('button', { name: 'Edit caps' }));
  await user.click(screen.getByRole('button', { name: 'Save caps' }));
  expect(await screen.findByText('The service did not accept these caps. Check both values and try again.')).toBeInTheDocument();
  status = 500;
  await user.click(screen.getByRole('button', { name: 'Save caps' }));
  expect(await screen.findByText('Could not save the caps. Try again.')).toBeInTheDocument();
  expect(screen.getByRole('dialog', { name: 'Monthly caps' })).toBeInTheDocument();
  expect(screen.getByLabelText('Monthly token cap')).toHaveValue('100000');
});

it('[REQ-076] the audit table and the numbers table follow the Artifact table: header style, 44 px text cells, small-button action cell', async () => {
  fakeApi();
  renderPage();
  const table = await auditTable();
  expect(within(table).getByRole('columnheader', { name: 'Time' })).toHaveClass('h-9.5', 'font-mono', 'text-overline', 'text-text-muted');
  expect(within(table).getByText('Ada Example').closest('td')).toHaveClass('py-3');
  expect(within(table).getAllByRole('button', { name: /Open/ })[0]!.closest('td')).toHaveClass('py-2');
  await userEvent.click(await screen.findByRole('button', { name: 'Show the numbers' }));
  const numbers = screen.getByRole('table', { name: 'AI usage per day' });
  expect(within(numbers).getAllByRole('columnheader')[1]).toHaveClass('h-9.5', 'font-mono', 'text-overline', 'text-text-muted');
  expect(within(numbers).getByText('12,000').closest('td')).toHaveClass('py-3');
});
