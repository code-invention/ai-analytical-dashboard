import { createEvent, fireEvent, render, screen } from '@testing-library/react';
import { axe } from 'jest-axe';
import { describe, expect, it, vi } from 'vitest';
import { Alert } from './alert';
import { Badge } from './badge';
import { Button } from './button';
import { SegmentedControl } from './segmented-control';
import { SkeletonText } from './skeleton';
import { Tabs } from './tabs';

const noop = () => {};
const tabs = [
  { id: 'a', label: 'One' },
  { id: 'b', label: 'Two' },
];
const options = [
  { value: 'x', label: 'X' },
  { value: 'y', label: 'Y' },
];

describe('type size and colour classes both survive cn (twMerge)', () => {
  it.each([
    ['primary', 'text-text-on-brand'],
    ['strong', 'text-text-inverse'],
    ['secondary', 'text-text-primary'],
    ['outline', 'text-text-link'],
    ['ghost', 'text-text-secondary'],
    ['danger', 'text-text-on-brand'],
  ] as const)('[REQ-076] Button %s keeps its size and colour classes', (variant, colour) => {
    render(<Button variant={variant}>Go</Button>);
    expect(screen.getByRole('button', { name: 'Go' })).toHaveClass('text-body', colour);
  });

  it('[REQ-076] Button sizes keep their type size and colour', () => {
    render(
      <>
        <Button size="sm">S</Button>
        <Button size="lg">L</Button>
      </>,
    );
    expect(screen.getByRole('button', { name: 'S' })).toHaveClass('text-label', 'text-text-on-brand');
    expect(screen.getByRole('button', { name: 'L' })).toHaveClass('text-body-lg', 'text-text-on-brand');
  });

  it('[REQ-076] Button without a variant is primary', () => {
    render(<Button>Go</Button>);
    expect(screen.getByRole('button', { name: 'Go' })).toHaveClass('bg-action-primary', 'text-text-on-brand');
  });

  it('[REQ-076] Badge keeps text-caption and its colour', () => {
    render(
      <>
        <Badge status="error">Late</Badge>
        <Badge kind="count">2</Badge>
      </>,
    );
    expect(screen.getByText('Late')).toHaveClass('text-caption', 'text-error-fg');
    expect(screen.getByText('2')).toHaveClass('text-caption', 'text-text-inverse');
  });

  it('[REQ-076] Tabs and SegmentedControl keep type size and colour', () => {
    render(
      <>
        <Tabs aria-label="T" value="a" onChange={noop} tabs={tabs} />
        <SegmentedControl aria-label="R" value="x" onChange={noop} options={options} />
      </>,
    );
    expect(screen.getByRole('tab', { name: 'One' })).toHaveClass('text-label', 'text-text-primary');
    expect(screen.getByRole('tab', { name: 'Two' })).toHaveClass('text-label', 'text-text-secondary');
    expect(screen.getByRole('button', { name: 'X' })).toHaveClass('text-label', 'text-text-primary');
    expect(screen.getByRole('button', { name: 'Y' })).toHaveClass('text-label', 'text-text-secondary');
  });

  it('[REQ-076] Alert keeps text-body and its colour', () => {
    render(<Alert status="warning" title="Careful" />);
    expect(screen.getByRole('alert')).toHaveClass('text-body', 'text-warning-fg');
  });
});

describe('review fixes', () => {
  it('[REQ-076] asChild forwards aria-disabled and aria-busy', () => {
    render(
      <Button asChild loading>
        <a href="/x">Go</a>
      </Button>,
    );
    const link = screen.getByRole('link', { name: 'Go' });
    expect(link).toHaveAttribute('aria-busy', 'true');
    expect(link).toHaveAttribute('aria-disabled', 'true');
  });

  it('[REQ-076] Tabs keeps the first tab focusable when value matches none', () => {
    render(<Tabs aria-label="T" value="none" onChange={noop} tabs={tabs} />);
    expect(screen.getByRole('tab', { name: 'One' })).toHaveAttribute('tabindex', '0');
    expect(screen.getByRole('tab', { name: 'Two' })).toHaveAttribute('tabindex', '-1');
  });

  it('[REQ-076] SkeletonText alone is busy and has a hidden loading text', async () => {
    const { container } = render(<SkeletonText />);
    expect(container.firstElementChild).toHaveAttribute('aria-busy', 'true');
    expect(screen.getByText('Loading…')).toHaveClass('sr-only');
    expect((await axe(container)).violations).toEqual([]);
  });
});

describe('second review round', () => {
  it('[REQ-076] a loading Button keeps its accessible name when visibility:hidden is applied', () => {
    const style = document.createElement('style');
    style.textContent = '.invisible{visibility:hidden}.opacity-0{opacity:0}';
    document.head.append(style);
    render(<Button loading>Save</Button>);
    const button = screen.getByRole('button', { name: 'Save' });
    expect(button.querySelector('.invisible')).toBeNull();
    expect(button.querySelector('.opacity-0')).not.toBeNull();
    style.remove();
  });

  it('[REQ-076] asChild link does not navigate while loading or disabled', () => {
    const clicks = vi.fn();
    render(
      <Button asChild disabled onClick={clicks}>
        <a href="/x">Go</a>
      </Button>,
    );
    const event = createEvent.click(screen.getByRole('link', { name: 'Go' }));
    fireEvent(screen.getByRole('link', { name: 'Go' }), event);
    expect(event.defaultPrevented).toBe(true);
    expect(clicks).not.toHaveBeenCalled();
  });

  it('[REQ-076] asChild link keeps its click when enabled', () => {
    const clicks = vi.fn();
    render(
      <Button asChild onClick={clicks}>
        <a href="/x">Go</a>
      </Button>,
    );
    const event = createEvent.click(screen.getByRole('link', { name: 'Go' }));
    fireEvent(screen.getByRole('link', { name: 'Go' }), event);
    expect(event.defaultPrevented).toBe(false);
    expect(clicks).toHaveBeenCalledTimes(1);
  });
});
