import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { describe, expect, it } from 'vitest';
import { AnswerSources } from './AnswerSources';

const sources = {
  metrics: [
    { key: 'utilization', version: '3', draft: false },
    { key: 'margin', version: '1', draft: true },
  ],
  freshness: [
    { source: 'moco', lastSuccessAt: '2026-11-30T08:00:00+00:00' },
    { source: 'jira', lastSuccessAt: null },
    { dataset: 'Budget plan', uploadedAt: '2026-11-20T09:00:00+00:00' },
  ],
  queries: ['{"sql":"select 1"}'],
  toolCalls: ['get_metric', 'run_sql'],
};

describe('AnswerSources', () => {
  it('[REQ-036] lists metrics with version, freshness, queries and tool calls', async () => {
    render(<AnswerSources sources={sources} />);
    const summary = screen.getByText('Sources');
    expect(summary.closest('details')).not.toHaveAttribute('open');
    await userEvent.click(summary);
    expect(screen.getByText(/utilization \(definition version 3\)/)).toBeInTheDocument();
    expect(screen.getByText(/moco: last synced/)).toBeInTheDocument();
    expect(screen.getByText('jira: never synced')).toBeInTheDocument();
    expect(screen.getByText('{"sql":"select 1"}')).toBeInTheDocument();
    expect(screen.getByText('run_sql')).toBeInTheDocument();
  });

  it('[REQ-036] labels a draft metric as a draft definition', () => {
    render(<AnswerSources sources={sources} />);
    expect(screen.getByText(/margin \(definition version 1\) \(draft definition\)/)).toBeInTheDocument();
    expect(screen.getByText(/utilization/).textContent).not.toMatch(/draft/);
  });

  it('[REQ-036] labels a get_metric shape with draftDefinition as a draft definition', () => {
    render(<AnswerSources sources={{ metrics: [{ metric: 'margin', definitionVersion: 2, draftDefinition: true }] }} />);
    expect(screen.getByText(/margin \(definition version 2\) \(draft definition\)/)).toBeInTheDocument();
  });

  it('[REQ-036] uses no heading levels inside the panel', async () => {
    render(<AnswerSources sources={sources} />);
    expect(screen.queryByRole('heading')).toBeNull();
  });

  it('[REQ-049] shows dataset name and upload date as freshness', () => {
    render(<AnswerSources sources={sources} />);
    expect(screen.getByText(/Budget plan: uploaded/)).toBeInTheDocument();
  });

  it('[REQ-036] accepts plain metric names and skips malformed entries', () => {
    render(
      <AnswerSources
        sources={{
          metrics: ['hours', 5, { version: '1' }],
          freshness: [3, { source: 'x', lastSuccessAt: 'bad' }, { dataset: 'D', uploadedAt: 'bad' }],
          queries: [1],
          toolCalls: 'no',
        }}
      />,
    );
    expect(screen.getByText('hours')).toBeInTheDocument();
    expect(screen.getByText('x: never synced')).toBeInTheDocument();
    expect(screen.getByText('D')).toBeInTheDocument();
  });

  it('[REQ-036] renders nothing for an empty or invalid payload', () => {
    const { container, rerender } = render(<AnswerSources sources={null} />);
    expect(container).toBeEmptyDOMElement();
    rerender(<AnswerSources sources={{ metrics: [], freshness: [], queries: [], toolCalls: [] }} />);
    expect(container).toBeEmptyDOMElement();
  });

  it('[REQ-036] has no accessibility violations when open', async () => {
    const { container } = render(<AnswerSources sources={sources} />);
    await userEvent.click(screen.getByText('Sources'));
    expect((await axe(container)).violations).toEqual([]);
  });
});
