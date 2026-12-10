import { configure, render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { afterEach, expect, it, vi } from 'vitest';
import { makeRouter } from '@/router';
import { auditQuery, emptyFilters } from './api';
import { BUSY_HOST_WAIT_MS, warmUpApp } from '@/test-warmup';

configure({ asyncUtilTimeout: BUSY_HOST_WAIT_MS });
warmUpApp('/admin/audit', () => fakeApi(), () => screen.findByRole('table', { name: 'Audit log entries' }, { timeout: 50_000 }));

afterEach(() => vi.unstubAllGlobals());

// Synthetic data only (ADR-008).
const entry = (n: number, content: string | null = 'How many hours did the Example team book?') => ({
  id: `00000000-0000-4000-8000-00000000000${n}`,
  at: `2026-12-0${n}T09:00:00Z`,
  userId: `user-${n}`,
  step: 'question',
  tool: n === 1 ? null : 'run_query',
  tokensIn: 1200,
  tokensOut: 340,
  costUsd: 0.0123,
  durationMs: 850,
  status: n === 2 ? 'failed' : 'ok',
  content,
});

interface Opts {
  roles?: string[];
  audit?: (url: URL) => Response | Promise<Response>;
  usage?: (url: URL) => Response;
  caps?: () => Response;
  put?: (body: unknown) => Response;
}

function fakeApi(opts: Opts = {}) {
  const fetchMock = vi.fn(async (path: string, init?: RequestInit) => {
    const url = new URL(path, 'http://x');
    const roles = opts.roles ?? ['admin', 'management'];
    if (url.pathname === '/api/me')
      return Response.json({ userId: 'u1', activeTenant: { id: 't', name: 'T' }, roles, tenants: [{ id: 't', name: 'T', roles }] });
    if (url.pathname === '/api/freshness') return Response.json([]);
    if (url.pathname === '/api/auth/csrf') return Response.json({ token: 'x' });
    if (url.pathname === '/api/admin/audit') return opts.audit?.(url) ?? Response.json({ items: [entry(1), entry(2)], nextCursor: null });
    if (url.pathname === '/api/admin/ai-usage') return opts.usage?.(url) ?? Response.json(usage(0.4));
    if (url.pathname === '/api/admin/ai-caps' && init?.method === 'PUT') return opts.put?.(JSON.parse(String(init.body))) ?? Response.json({});
    if (url.pathname === '/api/admin/ai-caps') return opts.caps?.() ?? Response.json(caps());
    return new Response(null, { status: 404 });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

const usage = (share: number) => ({
  granularity: 'day',
  buckets: [
    { date: '2026-12-02', tokens: 12000, costUsd: 0.5 },
    { date: '2026-12-01', tokens: 9000, costUsd: 0.25 },
  ],
  monthToDate: { tokens: 21000, costUsd: 0.75, monthlyTokenCap: 100000, monthlyCostCapUsd: 5, shareOfTokenCap: share, shareOfCostCap: 0.15 },
});
const caps = (extra = {}) => ({ monthlyTokenCap: 100000, monthlyCostCapUsd: 5, monthToDateTokens: 21000, monthToDateCostUsd: 0.75, warning: false, ...extra });

function renderAt(path: string) {
  const router = makeRouter(createMemoryHistory({ initialEntries: [path] }));
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

const auditCalls = (f: ReturnType<typeof fakeApi>) => f.mock.calls.map(([p]) => String(p)).filter((p) => p.startsWith('/api/admin/audit'));

it('[REQ-056] the audit list shows entries with a status word and has no axe violation', async () => {
  fakeApi();
  const { container } = renderAt('/admin/audit');
  expect(await screen.findByRole('table', { name: 'Audit log entries' })).toBeInTheDocument();
  expect(screen.getByText('Succeeded')).toBeInTheDocument();
  expect(screen.getByText('Failed')).toBeInTheDocument();
  expect((await axe(container)).violations).toEqual([]);
});

it('[REQ-056] applying filters sends them with a time zone and updates the list', async () => {
  const f = fakeApi({
    audit: (url) =>
      Response.json({ items: url.searchParams.get('userId') === 'user-2' ? [entry(2)] : [entry(1), entry(2)], nextCursor: null }),
  });
  renderAt('/admin/audit');
  await screen.findByRole('table');
  const user = userEvent.setup();
  await user.type(screen.getByLabelText('User ID'), 'user-2');
  await user.type(screen.getByLabelText('Tool'), 'run_query');
  await user.type(screen.getByLabelText('From date'), '2026-12-01');
  await user.click(screen.getByRole('button', { name: 'Apply filters' }));
  await waitFor(() => expect(screen.getAllByRole('row')).toHaveLength(2));
  const last = new URL(auditCalls(f).at(-1)!, 'http://x').searchParams;
  expect(last.get('userId')).toBe('user-2');
  expect(last.get('tool')).toBe('run_query');
  expect(last.get('from')).toMatch(/Z$/);
  await user.click(screen.getByRole('button', { name: 'Clear filters' }));
  await waitFor(() => expect(screen.getAllByRole('row')).toHaveLength(3));
});

it('[REQ-056] the filter query adds an end of day with a time zone', () => {
  const q = new URL(auditQuery({ ...emptyFilters, to: '2026-12-02' }, 'abc'), 'http://x').searchParams;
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
  renderAt('/admin/audit');
  const user = userEvent.setup();
  await user.click(await screen.findByRole('button', { name: 'Load more' }));
  await waitFor(() => expect(screen.getAllByRole('row')).toHaveLength(4));
  expect(screen.queryByRole('button', { name: 'Load more' })).toBeNull();
  expect(auditCalls(f).at(-1)).toContain('cursor=c1');
});

it('[REQ-056] an entry opens with its content for an Admin with the Management role', async () => {
  fakeApi();
  renderAt('/admin/audit');
  const user = userEvent.setup();
  await user.click((await screen.findAllByRole('button', { name: /^Open question entry/ }))[0]);
  const detail = screen.getByRole('region', { name: 'Entry details' });
  expect(within(detail).getByText('How many hours did the Example team book?')).toBeInTheDocument();
});

it('[REQ-056] an entry without content tells an Admin without Management which role is needed', async () => {
  fakeApi({ roles: ['admin'], audit: () => Response.json({ items: [entry(1, null)], nextCursor: null }) });
  renderAt('/admin/audit');
  const user = userEvent.setup();
  await user.click(await screen.findByRole('button', { name: /^Open question entry/ }));
  expect(screen.getByText('You need the Management role to see the content.')).toBeInTheDocument();
});

it('[REQ-056] a Management Admin sees that an entry has no stored content', async () => {
  fakeApi({ audit: () => Response.json({ items: [entry(1, null)], nextCursor: null }) });
  renderAt('/admin/audit');
  const user = userEvent.setup();
  await user.click(await screen.findByRole('button', { name: /^Open question entry/ }));
  expect(screen.getByText('No content is stored for this entry.')).toBeInTheDocument();
});

it('[REQ-056] the audit screen shows the empty and the error states, and a non-Admin is refused', async () => {
  fakeApi({ audit: () => Response.json({ items: [], nextCursor: null }) });
  const first = renderAt('/admin/audit');
  expect(await screen.findByText('No entries match')).toBeInTheDocument();
  first.unmount();
  fakeApi({ audit: () => new Response(null, { status: 500 }) });
  const second = renderAt('/admin/audit');
  expect(await screen.findByText('Could not load the audit log.')).toBeInTheDocument();
  second.unmount();
  const f = fakeApi({ roles: ['management'] });
  renderAt('/admin/audit');
  expect(await screen.findByText('Only Admins can open this page.')).toBeInTheDocument();
  expect(auditCalls(f)).toHaveLength(0);
});

it('[REQ-056] the audit screen shows a loading state', async () => {
  fakeApi({ audit: () => new Promise<Response>(() => {}) });
  renderAt('/admin/audit');
  expect((await screen.findAllByText('Loading…')).length).toBeGreaterThan(0);
});

it('[REQ-059] usage shows tokens and cost per day, switches to months, and has no axe violation', async () => {
  const f = fakeApi({
    usage: (url) => Response.json(url.searchParams.get('granularity') === 'month' ? { ...usage(0.4), granularity: 'month', buckets: [{ date: '2026-12-01', tokens: 21000, costUsd: 0.75 }] } : usage(0.4)),
  });
  const { container } = renderAt('/admin/ai-usage');
  const table = await screen.findByRole('table', { name: 'AI usage per day' });
  expect(within(table).getByText('12,000')).toBeInTheDocument();
  expect(within(table).getByText('$0.50')).toBeInTheDocument();
  expect(screen.getByText('40% of the cap of 100,000')).toBeInTheDocument();
  expect(screen.queryByText('AI use is at 80% of a monthly cap or more.')).toBeNull();
  expect((await axe(container)).violations).toEqual([]);
  await userEvent.setup().click(screen.getByRole('button', { name: 'Month' }));
  expect(await screen.findByRole('table', { name: 'AI usage per month' })).toBeInTheDocument();
  expect(f.mock.calls.some(([p]) => String(p).includes('granularity=month'))).toBe(true);
});

it('[REQ-059] [REQ-060] usage at 85% shows a text warning and at 100% the cap-reached alert', async () => {
  fakeApi({ usage: () => Response.json(usage(0.85)) });
  const first = renderAt('/admin/ai-usage');
  expect(await screen.findByText('AI use is at 80% of a monthly cap or more.')).toBeInTheDocument();
  expect(screen.getByText('85% of the cap of 100,000')).toBeInTheDocument();
  first.unmount();
  fakeApi({ usage: () => Response.json(usage(1.02)) });
  renderAt('/admin/ai-usage');
  expect(await screen.findByText('A monthly cap is reached.')).toBeInTheDocument();
});

it('[REQ-059] usage without caps says so, and shows empty and error states', async () => {
  const none = { ...usage(0), monthToDate: { tokens: 0, costUsd: 0, monthlyTokenCap: null, monthlyCostCapUsd: null, shareOfTokenCap: null, shareOfCostCap: null }, buckets: [] };
  fakeApi({ usage: () => Response.json(none) });
  const first = renderAt('/admin/ai-usage');
  expect(await screen.findByText('No AI use yet')).toBeInTheDocument();
  expect(screen.getAllByText('No cap set')).toHaveLength(2);
  first.unmount();
  fakeApi({ usage: () => new Response(null, { status: 500 }) });
  renderAt('/admin/ai-usage');
  expect(await screen.findByText('Could not load the AI usage.')).toBeInTheDocument();
});

it('[REQ-060] saving caps sends them with the CSRF token and shows them after the save', async () => {
  let saved = caps();
  const f = fakeApi({
    caps: () => Response.json(saved),
    put: (body: unknown) => {
      saved = caps(body as object);
      return Response.json(body);
    },
  });
  const { container } = renderAt('/admin/ai-caps');
  const tokens = await screen.findByLabelText('Monthly token cap');
  expect((await axe(container)).violations).toEqual([]);
  const user = userEvent.setup();
  await user.clear(tokens);
  await user.type(tokens, '250000');
  await user.clear(screen.getByLabelText('Monthly cost cap (USD)'));
  await user.click(screen.getByRole('button', { name: 'Save caps' }));
  expect(await screen.findByText('Caps saved. They apply from the next question.')).toBeInTheDocument();
  const put = f.mock.calls.find(([, init]) => init?.method === 'PUT')!;
  expect(JSON.parse(String(put[1]!.body))).toEqual({ monthlyTokenCap: 250000, monthlyCostCapUsd: null });
  expect(new Headers(put[1]!.headers).get('X-CSRF-Token')).toBe('x');
  await waitFor(() => expect(screen.getByLabelText('Monthly token cap')).toHaveValue('250000'));
});

it('[REQ-060] a wrong cap is refused in the form and the 80% warning shows on the caps screen', async () => {
  const f = fakeApi({ caps: () => Response.json(caps({ warning: true })) });
  renderAt('/admin/ai-caps');
  const user = userEvent.setup();
  await user.type(await screen.findByLabelText('Monthly cost cap (USD)'), '5.999');
  expect(screen.getByText('AI use is at 80% of a monthly cap or more.')).toBeInTheDocument();
  await user.click(screen.getByRole('button', { name: 'Save caps' }));
  expect(screen.getByText('Enter an amount above 0 with at most 2 decimals, or leave the field empty.')).toBeInTheDocument();
  expect(screen.getByLabelText('Monthly cost cap (USD)')).toHaveAttribute('aria-invalid', 'true');
  expect(f.mock.calls.some(([, init]) => init?.method === 'PUT')).toBe(false);
});

it('[REQ-060] a 422 and a server error from the save show a message and keep the values', async () => {
  let status = 422;
  fakeApi({ put: () => new Response(null, { status }) });
  renderAt('/admin/ai-caps');
  const user = userEvent.setup();
  await user.click(await screen.findByRole('button', { name: 'Save caps' }));
  expect(await screen.findByText('The service did not accept these caps. Check both values and try again.')).toBeInTheDocument();
  status = 500;
  await user.click(screen.getByRole('button', { name: 'Save caps' }));
  expect(await screen.findByText('Could not save the caps. Try again.')).toBeInTheDocument();
  expect(screen.getByLabelText('Monthly token cap')).toHaveValue('100000');
});

it('[REQ-060] the caps screen shows loading and error states', async () => {
  fakeApi({ caps: () => new Response(null, { status: 500 }) });
  const first = renderAt('/admin/ai-caps');
  expect(await screen.findByText('Could not load the AI caps.')).toBeInTheDocument();
  first.unmount();
  fakeApi({ caps: () => new Promise<Response>(() => {}) as unknown as Response });
  renderAt('/admin/ai-caps');
  expect((await screen.findAllByText('Loading…')).length).toBeGreaterThan(0);
});

it('[REQ-076] the audit table follows the Artifact table: header style, 44 px text cells, small-button action cell', async () => {
  fakeApi();
  renderAt('/admin/audit');
  const table = await screen.findByRole('table', { name: 'Audit log entries' });
  expect(within(table).getByRole('columnheader', { name: 'Time' })).toHaveClass('h-9.5', 'font-mono', 'text-overline', 'text-text-muted');
  expect(within(table).getByText('user-1').closest('td')).toHaveClass('py-3');
  expect(within(table).getAllByRole('button', { name: /Open/ })[0].closest('td')).toHaveClass('py-2');
});

it('[REQ-076] the usage table follows the Artifact table: header style and 44 px rows', async () => {
  fakeApi();
  renderAt('/admin/ai-usage');
  const table = await screen.findByRole('table', { name: 'AI usage per day' });
  expect(within(table).getAllByRole('columnheader')[1]).toHaveClass('h-9.5', 'font-mono', 'text-overline', 'text-text-muted');
  expect(within(table).getByText('12,000').closest('td')).toHaveClass('py-3');
});
