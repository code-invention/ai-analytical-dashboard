import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { describe, expect, it } from 'vitest';
import { AnswerSources } from './AnswerSources';

const hoursAgo = (n: number) => new Date(Date.now() - n * 3600 * 1000).toISOString();
const sources = {
  metrics: [{ key: 'utilization' }, { key: 'margin' }],
  freshness: [
    { source: 'moco', lastSuccessAt: hoursAgo(2) },
    { dataset: 'Budget plan', uploadedAt: hoursAgo(72) },
  ],
  queries: ['select sum(hours) from time_entries'],
  toolCalls: ['get_metric', 'run_sql'],
};

describe('AnswerSources', () => {
  it('[REQ-036] [REQ-049] shows numbered chips with the metrics and the freshness', () => {
    render(<AnswerSources sources={sources} />);
    const chips = within(screen.getByRole('list', { name: 'Sources' })).getAllByRole('listitem');
    expect(chips.map((c) => c.textContent)).toEqual([
      '1utilization',
      '2margin',
      '3MOCO · 2h ago',
      '4Budget plan · uploaded 3d ago',
    ]);
  });

  it('[REQ-036] [REQ-076] opens the queries and tool calls by keyboard', async () => {
    const user = userEvent.setup();
    render(<AnswerSources sources={sources} />);
    expect(screen.getByText('select sum(hours) from time_entries')).not.toBeVisible();
    await user.tab();
    expect(screen.getByText('Show queries and tool calls')).toHaveFocus();
    // jsdom does not toggle <details> on Enter; the Playwright spec checks the real key.
    await user.click(screen.getByText('Show queries and tool calls'));
    expect(screen.getByText('select sum(hours) from time_entries')).toBeVisible();
    expect(screen.getByText('run_sql')).toBeVisible();
  });

  it('[REQ-036] has no details part without queries and tool calls', () => {
    render(<AnswerSources sources={{ metrics: ['hours'] }} />);
    expect(screen.queryByText('Show queries and tool calls')).toBeNull();
  });

  // An answer saved before 2026-12-15 still carries a version and a draft flag; the chip ignores both.
  it('[REQ-036] reads an old get_metric shape and a plain name, and shows just-now and never-synced times', () => {
    render(
      <AnswerSources
        sources={{
          metrics: [{ metric: 'margin', definitionVersion: 2, draftDefinition: true }, 'hours'],
          freshness: [
            { source: 'jira', lastSuccessAt: null },
            { source: 'moco', lastSuccessAt: new Date().toISOString() },
            { dataset: 'D', uploadedAt: 'bad' },
          ],
        }}
      />,
    );
    expect(screen.getByText('margin')).toBeInTheDocument();
    expect(screen.getByText('hours')).toBeInTheDocument();
    expect(screen.queryByText(/draft|v2/)).not.toBeInTheDocument();
    expect(screen.getByText('JIRA · never synced')).toBeInTheDocument();
    expect(screen.getByText('MOCO · just now')).toBeInTheDocument();
    expect(screen.getByText('D')).toBeInTheDocument();
  });

  it('[REQ-036] skips malformed entries and renders nothing for an empty or invalid payload', () => {
    const { container, rerender } = render(
      <AnswerSources
        sources={{
          metrics: [5, { version: '1' }],
          freshness: [3, { x: 1 }],
          queries: [1],
          toolCalls: 'no',
        }}
      />,
    );
    expect(container).toBeEmptyDOMElement();
    rerender(<AnswerSources sources={null} />);
    expect(container).toBeEmptyDOMElement();
  });

  it('[REQ-036] uses no heading levels in the sources', () => {
    render(<AnswerSources sources={sources} />);
    expect(screen.queryByRole('heading')).toBeNull();
  });

  it('[REQ-076] has no accessibility violations when open', async () => {
    const { container } = render(<AnswerSources sources={sources} />);
    await userEvent.click(screen.getByText('Show queries and tool calls'));
    expect((await axe(container)).violations).toEqual([]);
  });
});
