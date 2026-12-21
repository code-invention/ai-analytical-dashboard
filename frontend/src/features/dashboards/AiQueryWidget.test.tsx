import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { afterEach, expect, it, vi } from 'vitest';
import type { WidgetSpec } from '@/generated/widget-spec';
import { AiQueryWidget, aiQueryPath, type AiQuerySource } from './AiQueryWidget';

const SQL = 'SELECT stage, sum(deal_count) AS deals FROM v_pipeline GROUP BY stage';
const SPEC: WidgetSpec = { spec_version: 1, type: 'table', title: 'Deals by stage', query: { ai_query: true } };
const ROWS = { columns: [{ name: 'stage' }, { name: 'deals' }], rows: [['won', 2]], truncated: false };

afterEach(() => vi.unstubAllGlobals());

function show(answers: Response[], props: Partial<Parameters<typeof AiQueryWidget>[0]> = {}) {
  const calls: { path: string; method: string; body: unknown }[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string, init: RequestInit = {}) => {
      calls.push({ path, method: init.method ?? 'GET', body: init.body });
      return answers.shift() ?? new Response(null, { status: 500 });
    }),
  );
  const source: AiQuerySource = { widgetId: 'w1' };
  const view = render(
    <QueryClientProvider client={new QueryClient()}>
      <AiQueryWidget spec={SPEC} source={source} sql={SQL} {...props} />
    </QueryClientProvider>,
  );
  return { calls, view };
}

it('[REQ-037] a widget on an AI query reads its rows by reference and always shows the mark', async () => {
  const { calls, view } = show([Response.json(ROWS)]);
  expect(await screen.findByText('won')).toBeInTheDocument();
  expect(screen.getByText('AI query, not an approved metric')).toBeInTheDocument();
  // The browser names the widget. It does not send the SQL.
  expect(calls).toEqual([{ path: '/api/widgets/w1/ai-query', method: 'GET', body: undefined }]);
  expect(screen.queryByText('Filter does not apply')).not.toBeInTheDocument();
  expect((await axe(view.container)).violations).toEqual([]);
});

it('[REQ-042] "Show query" opens the SQL with the note that it is not an approved metric', async () => {
  show([Response.json(ROWS)]);
  const user = userEvent.setup();
  await user.click(await screen.findByRole('button', { name: 'Show query' }));
  const dialog = screen.getByRole('dialog', { name: 'Query of "Deals by stage"' });
  expect(within(dialog).getByText(SQL)).toBeInTheDocument();
  expect(within(dialog).getByText(/It is not an approved metric/)).toBeInTheDocument();
  expect((await axe(dialog)).violations).toEqual([]);
  await user.click(within(dialog).getByRole('button', { name: 'Close' }));
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
});

it('[REQ-042] a widget without the SQL text shows the mark and no "Show query"', async () => {
  show([Response.json(ROWS)], { sql: null });
  expect(await screen.findByText('won')).toBeInTheDocument();
  expect(screen.getByText('AI query, not an approved metric')).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Show query' })).not.toBeInTheDocument();
});

it('[REQ-037] the widget says when the query has more rows, and when the dashboard filters do not apply', async () => {
  show([Response.json({ ...ROWS, truncated: true })], { filtered: true });
  expect(await screen.findByText('The widget shows the first 500 rows of the query.')).toBeInTheDocument();
  expect(screen.getByText('Filter does not apply')).toBeInTheDocument();
});

it('[REQ-037] a refused query shows the error state with the mark, and Retry asks again', async () => {
  const { calls } = show([new Response(null, { status: 422 }), Response.json(ROWS)]);
  expect(await screen.findByText('Could not load this widget')).toBeInTheDocument();
  expect(screen.getByText('AI query, not an approved metric')).toBeInTheDocument();
  await userEvent.setup().click(screen.getByRole('button', { name: 'Retry' }));
  expect(await screen.findByText('won')).toBeInTheDocument();
  expect(calls).toHaveLength(2);
});

it('[REQ-042] a step of a pending proposal has its own path, with the conversation', () => {
  expect(aiQueryPath({ proposalId: 'p 1', sessionId: 's1', step: 2 })).toBe(
    '/api/approvals/p%201/steps/2/ai-query?sessionId=s1',
  );
  expect(aiQueryPath({ proposalId: 'p1', step: 0 })).toBe('/api/approvals/p1/steps/0/ai-query');
});
