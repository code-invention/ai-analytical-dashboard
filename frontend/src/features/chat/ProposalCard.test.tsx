import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { setCsrfToken } from '@/api/client';
import { MessageItem } from './MessageItem';
import { asProposal, ProposalCard } from './ProposalCard';

const spec = (title: string) => ({
  type: 'kpi',
  title,
  query: { source: 'metric', metric: 'hours' },
});
const raw = (current: unknown = null) => ({
  id: 'p1',
  spec: spec('Proposed hours'),
  spec_hash: 'a'.repeat(64),
  dashboard_id: 'd1',
  current_spec: current,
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
      if (path === '/api/query')
        return {
          ok: true,
          status: 200,
          json: async () => ({
            results: [{ widgetId: 'chat', columns: ['v'], rows: [[7]] }],
          }),
        };
      return { ok: decision < 400, status: decision, json: async () => ({}) };
    }),
  );
  return calls;
}

function show(value: unknown) {
  const client = new QueryClient();
  const invalidate = vi.spyOn(client, 'invalidateQueries');
  const view = render(
    <QueryClientProvider client={client}>
      <ProposalCard proposal={asProposal(value)!} />
    </QueryClientProvider>,
  );
  return { invalidate, view };
}

beforeEach(() => setCsrfToken('t'));
afterEach(() => vi.unstubAllGlobals());

describe('proposal card', () => {
  it('[REQ-042] shows the proposed widget for a new widget, with no current widget', async () => {
    stub();
    show(raw());
    expect(
      await screen.findByRole('region', { name: 'Proposed widget' }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole('region', { name: 'Current widget' }),
    ).not.toBeInTheDocument();
    expect(
      screen.getByRole('heading', { name: 'Proposed new widget' }),
    ).toBeInTheDocument();
  });

  it('[REQ-042] shows the current and the proposed widget side by side for a change', async () => {
    stub();
    show(raw(spec('Current hours')));
    expect(
      await screen.findByRole('region', { name: 'Current widget' }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('region', { name: 'Proposed widget' }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('heading', { name: 'Proposed widget change' }),
    ).toBeInTheDocument();
  });

  it('[REQ-043] approve posts the spec hash and refreshes the dashboards', async () => {
    const calls = stub();
    const { invalidate } = show(raw());
    await userEvent
      .setup()
      .click(screen.getByRole('button', { name: 'Approve' }));
    expect(await screen.findByText(/Approved/)).toBeInTheDocument();
    const call = calls.find((c) => c.path === '/api/approvals/p1/approve')!;
    expect(JSON.parse(call.body!)).toEqual({
      specHash: 'a'.repeat(64),
      dashboardId: 'd1',
    });
    expect(invalidate).toHaveBeenCalledWith({ queryKey: ['dashboards'] });
    expect(
      screen.queryByRole('button', { name: 'Reject' }),
    ).not.toBeInTheDocument();
  });

  it('[REQ-043] reject leaves the dashboards untouched', async () => {
    const calls = stub();
    const { invalidate } = show(raw());
    await userEvent
      .setup()
      .click(screen.getByRole('button', { name: 'Reject' }));
    expect(
      await screen.findByText(/dashboard is unchanged/),
    ).toBeInTheDocument();
    expect(calls.some((c) => c.path === '/api/approvals/p1/reject')).toBe(true);
    expect(invalidate).not.toHaveBeenCalled();
  });

  it('[REQ-043] a failed decision shows an error and keeps the buttons', async () => {
    stub(409);
    show(raw());
    await userEvent
      .setup()
      .click(screen.getByRole('button', { name: 'Approve' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'could not be saved',
    );
    await waitFor(() =>
      expect(screen.getByRole('button', { name: 'Approve' })).toBeEnabled(),
    );
  });

  it('[REQ-076] buttons work with the keyboard and the card has no axe violations', async () => {
    stub();
    const { view } = show(raw());
    await screen.findByRole('region', { name: 'Proposed widget' });
    await waitFor(() =>
      expect(screen.queryByRole('status')).not.toBeInTheDocument(),
    );
    expect((await axe(view.container)).violations).toEqual([]);
    await userEvent.setup().tab();
    expect(screen.getByRole('button', { name: 'Approve' })).toHaveFocus();
  });

  it('[REQ-042] ignores a malformed proposal event', () => {
    expect(asProposal({ id: 1 })).toBeNull();
    expect(asProposal(null)).toBeNull();
  });

  it('[REQ-042] an assistant message with a proposal shows one approval card', async () => {
    stub();
    render(
      <QueryClientProvider client={new QueryClient()}>
        <ul>
          <MessageItem
            busy={false}
            message={{ role: 'assistant', text: '', steps: [], widgets: [], proposal: raw() }}
          />
        </ul>
      </QueryClientProvider>,
    );
    expect(await screen.findAllByRole('button', { name: 'Approve' })).toHaveLength(1);
  });
});
