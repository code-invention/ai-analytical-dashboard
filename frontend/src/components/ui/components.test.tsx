import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { useState } from 'react';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { describe, expect, it, vi } from 'vitest';
import { Alert } from './alert';
import { Badge } from './badge';
import { Button } from './button';
import { Card, CardHeader } from './card';
import { EmptyState } from './empty-state';
import { ErrorState } from './error-state';
import { SegmentedControl } from './segmented-control';
import { Skeleton, SkeletonCard } from './skeleton';
import { StatCard } from './stat-card';
import { Tabs } from './tabs';

const icon = <svg viewBox="0 0 16 16" />;

describe('Button', () => {
  it.each(['primary', 'strong', 'secondary', 'outline', 'ghost', 'danger', 'danger-outline', 'default'] as const)(
    '[REQ-076] variant %s renders without axe violations',
    async (variant) => {
      const { container } = render(<Button variant={variant}>Save</Button>);
      expect((await axe(container)).violations).toEqual([]);
    },
  );

  it('[REQ-076] default is an alias of primary, sizes map to the token heights', () => {
    render(
      <>
        <Button variant="default">A</Button>
        <Button variant="primary" size="sm">
          B
        </Button>
        <Button size="lg">C</Button>
      </>,
    );
    expect(screen.getByRole('button', { name: 'A' }).className).toContain('bg-action-primary');
    expect(screen.getByRole('button', { name: 'B' }).className).toContain('h-7');
    expect(screen.getByRole('button', { name: 'C' }).className).toContain('h-11');
  });

  it('[REQ-076] loading disables the button, sets aria-busy and keeps the name', async () => {
    const { container } = render(<Button loading>Save</Button>);
    const button = screen.getByRole('button', { name: 'Save' });
    expect(button).toBeDisabled();
    expect(button).toHaveAttribute('aria-busy', 'true');
    expect((await axe(container)).violations).toEqual([]);
  });

  it('[REQ-076] asChild renders the child element', () => {
    render(
      <Button asChild>
        <a href="/x">Go</a>
      </Button>,
    );
    expect(screen.getByRole('link', { name: 'Go' })).toHaveClass('inline-flex', 'bg-action-primary');
  });
});

describe('Badge', () => {
  it('[REQ-076] status badge shows a dot and a word, tag and count use their shapes', async () => {
    const { container } = render(
      <>
        <Badge status="success">Healthy</Badge>
        <Badge kind="tag">Finance</Badge>
        <Badge kind="count">4</Badge>
      </>,
    );
    expect(screen.getByText('Healthy')).toHaveClass('rounded-full', 'bg-success-bg', 'text-success-fg');
    expect(screen.getByText('Healthy').querySelector('span')).toHaveClass('bg-success');
    expect(screen.getByText('Finance')).toHaveClass('rounded-xs');
    expect(screen.getByText('4')).toHaveClass('bg-action-strong');
    expect((await axe(container)).violations).toEqual([]);
  });
});

describe('Card', () => {
  it('[REQ-076] card, compact and interactive use the surface tokens', async () => {
    const { container } = render(
      <>
        <Card data-testid="a">
          <CardHeader title="Revenue" meta="Last 30 days" actions={<Button size="sm">Export</Button>} />
        </Card>
        <Card data-testid="b" compact interactive />
      </>,
    );
    expect(screen.getByTestId('a')).toHaveClass('bg-bg-surface', 'border-border-default', 'rounded-lg', 'p-5');
    expect(screen.getByTestId('b')).toHaveClass('p-4', 'hover:shadow-lift');
    expect(screen.getByRole('heading', { name: 'Revenue' })).toBeInTheDocument();
    expect((await axe(container)).violations).toEqual([]);
  });

  it('[REQ-076] a header with a media tile shows the tile before the title', () => {
    render(<CardHeader title="Revenue" meta="Last 30 days" media={<span data-testid="tile" />} />);
    const tile = screen.getByTestId('tile');
    expect(tile.nextElementSibling).toContainElement(screen.getByRole('heading', { name: 'Revenue' }));
  });
});

describe('StatCard', () => {
  it('[REQ-076] shows label, value, delta word and sub line', async () => {
    const { container } = render(
      <StatCard label="Utilisation" value="78.4%" delta="+12.4%" tone="success" sub="vs. previous 30 days" />,
    );
    expect(screen.getByText('Utilisation')).toBeInTheDocument();
    expect(screen.getByText('78.4%')).toHaveClass('tabular-nums');
    expect(screen.getByText('+12.4%')).toHaveClass('text-success-fg');
    expect(screen.getByText('vs. previous 30 days')).toBeInTheDocument();
    expect((await axe(container)).violations).toEqual([]);
  });

  it('[REQ-076] delta and sub line are optional', () => {
    render(<StatCard label="Open" value="12" />);
    expect(screen.queryByText(/vs\./)).not.toBeInTheDocument();
  });
});

describe('Tabs', () => {
  function Harness() {
    const [value, setValue] = useState('a');
    return (
      <Tabs
        aria-label="Sections"
        value={value}
        onChange={setValue}
        tabs={[
          { id: 'a', label: 'Overview', count: 3 },
          { id: 'b', label: 'Details' },
          { id: 'c', label: 'History' },
        ]}
      />
    );
  }

  it('[REQ-076] has tab semantics and no axe violations', async () => {
    const { container } = render(<Harness />);
    expect(screen.getByRole('tablist', { name: 'Sections' })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: /Overview/ })).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByRole('tab', { name: 'Details' })).toHaveAttribute('tabindex', '-1');
    expect((await axe(container)).violations).toEqual([]);
  });

  it('[REQ-076] arrow, Home and End keys move the selection', async () => {
    const user = userEvent.setup();
    render(<Harness />);
    await user.click(screen.getByRole('tab', { name: /Overview/ }));
    await user.keyboard('{ArrowRight}');
    expect(screen.getByRole('tab', { name: 'Details' })).toHaveAttribute('aria-selected', 'true');
    await user.keyboard('{End}');
    expect(screen.getByRole('tab', { name: 'History' })).toHaveFocus();
    await user.keyboard('{ArrowRight}');
    expect(screen.getByRole('tab', { name: /Overview/ })).toHaveFocus();
    await user.keyboard('{ArrowLeft}');
    expect(screen.getByRole('tab', { name: 'History' })).toHaveAttribute('aria-selected', 'true');
    await user.keyboard('{Home}');
    expect(screen.getByRole('tab', { name: /Overview/ })).toHaveAttribute('aria-selected', 'true');
  });
});

describe('SegmentedControl', () => {
  it('[REQ-076] marks the pressed option and reports a change', async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    const { container } = render(
      <SegmentedControl
        aria-label="Range"
        value="30d"
        onChange={onChange}
        options={[
          { value: '30d', label: '30d' },
          { value: '90d', label: '90d' },
        ]}
      />,
    );
    expect(screen.getByRole('button', { name: '30d' })).toHaveAttribute('aria-pressed', 'true');
    await user.click(screen.getByRole('button', { name: '90d' }));
    expect(onChange).toHaveBeenCalledWith('90d');
    expect((await axe(container)).violations).toEqual([]);
  });
});

describe('EmptyState', () => {
  it('[REQ-076] shows title, sentence and actions with a dashed box', async () => {
    const { container } = render(
      <EmptyState
        icon={icon}
        title="No team members yet"
        description="Sync MOCO to see people here."
        actions={<Button>Sync</Button>}
      />,
    );
    expect(screen.getByRole('heading', { name: 'No team members yet' })).toBeInTheDocument();
    expect(container.firstElementChild).toHaveClass('border-dashed', 'border-border-strong');
    expect((await axe(container)).violations).toEqual([]);
  });

  it('[REQ-076] compact variant uses less padding', () => {
    const { container } = render(<EmptyState compact title="Nothing here" />);
    expect(container.firstElementChild).toHaveClass('p-6');
  });
});

describe('ErrorState', () => {
  it('[REQ-076] is an alert and Retry runs onRetry once by keyboard', async () => {
    const user = userEvent.setup();
    const onRetry = vi.fn();
    const { container } = render(
      <ErrorState
        title="Could not load the metrics"
        description="Check your connection and retry."
        onRetry={onRetry}
      />,
    );
    expect(screen.getByRole('alert')).toHaveClass('bg-error-bg', 'border-error-border', 'text-error-fg');
    await user.tab();
    expect(screen.getByRole('button', { name: 'Retry' })).toHaveFocus();
    await user.keyboard('{Enter}');
    expect(onRetry).toHaveBeenCalledTimes(1);
    expect((await axe(container)).violations).toEqual([]);
  });
});

describe('Skeleton', () => {
  it('[REQ-076] card container is busy and has a hidden loading text', async () => {
    const { container } = render(<SkeletonCard />);
    expect(container.firstElementChild).toHaveAttribute('aria-busy', 'true');
    expect(screen.getByText('Loading…')).toHaveClass('sr-only');
    expect(container.querySelectorAll('.skeleton').length).toBeGreaterThan(1);
    expect((await axe(container)).violations).toEqual([]);
  });

  it('[REQ-076] shimmers at 1.4 s and has no animation under prefers-reduced-motion', () => {
    render(<Skeleton data-testid="s" />);
    expect(screen.getByTestId('s')).toHaveClass('skeleton', 'bg-bg-muted');
    const css = readFileSync(resolve(import.meta.dirname, '../../index.css'), 'utf8');
    expect(css).toMatch(/\.skeleton\s*\{[^}]*animation:\s*skeleton-shimmer 1\.4s/);
    expect(css).toMatch(/@media \(prefers-reduced-motion: reduce\)\s*\{\s*\.skeleton\s*\{\s*animation:\s*none;/);
  });
});

describe('Alert', () => {
  it.each(['info', 'success', 'warning', 'error'] as const)(
    '[REQ-076] %s alert has no axe violations',
    async (status) => {
      const { container } = render(
        <Alert status={status} title="Heads up" icon={icon} action={<Button size="sm">Undo</Button>}>
          Something changed.
        </Alert>,
      );
      expect(screen.getByText('Heads up').closest('div[role]')).toHaveClass(`bg-${status}-bg`);
      expect((await axe(container)).violations).toEqual([]);
    },
  );
});
