import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { expect, it, vi } from 'vitest';
import { KpiTile } from './KpiTile';
import type { QueryResult } from './types';

const result = (value: number | null, compare?: (number | null)[][] | null): QueryResult => ({
  columns: ['hours'],
  rows: [[value]],
  compareRows: compare,
});

function line(text: RegExp | string) {
  return screen.getByText(text);
}

it('[REQ-029] shows the column heading under the value only when it says more than the widget title', () => {
  const { rerender } = render(<KpiTile data={result(42)} title="Hours" />);
  expect(screen.getByText('42')).toBeInTheDocument();
  expect(screen.queryByText('Hours')).toBeNull();
  rerender(<KpiTile data={result(42)} title="Logged in Moco" />);
  expect(screen.getByText('Hours')).toBeInTheDocument();
});

it('[REQ-034] shows the change as a percentage with an arrow and the period in words', () => {
  render(<KpiTile data={result(112, [[100]])} compareTo="previous_period" />);
  expect(line('+12%')).toBeInTheDocument();
  expect(screen.getByText('↑', { exact: false })).toHaveAttribute('aria-hidden', 'true');
});

it('[REQ-034] shows a fall with a down arrow and a minus sign', () => {
  render(<KpiTile data={result(75, [[100]])} compareTo="previous_year" />);
  expect(line('-25%')).toBeInTheDocument();
  expect(screen.getByText('↓', { exact: false })).toHaveAttribute('aria-hidden', 'true');
});

it('[REQ-034] shows the absolute change, not a percentage, when the comparison value is 0', () => {
  render(<KpiTile data={result(5, [[0]])} compareTo="2026-01" />);
  expect(line('+5')).toBeInTheDocument();
  expect(screen.queryByText(/%/)).toBeNull();
});

it('[REQ-034] says "No change" when the value equals the comparison value', () => {
  render(<KpiTile data={result(10, [[10]])} compareTo="previous_period" />);
  expect(line('No change')).toBeInTheDocument();
});

it('[REQ-034] divides by the size of a negative comparison value', () => {
  render(<KpiTile data={result(-5, [[-10]])} compareTo="previous_period" />);
  expect(line('+50%')).toBeInTheDocument();
});

it.each([[null], [undefined]])('[REQ-034] shows "No data" text when the comparison value is %s', (compare) => {
  render(<KpiTile data={result(10, compare === null ? [[null]] : undefined)} compareTo="previous_period" />);
  expect(line(/No data for the comparison period/)).toBeInTheDocument();
});

it('[REQ-034] shows no change line without compare_to', () => {
  render(<KpiTile data={result(10, [[5]])} />);
  expect(screen.queryByText(/ vs /)).toBeNull();
});

it.each([
  [90, '10 below target'],
  [130, '30 above target'],
  [100, 'On target'],
])('[REQ-034] shows the gap to the target in words: value %s reads "%s"', (value, text) => {
  render(<KpiTile data={result(value)} target={100} />);
  expect(line(text)).toBeInTheDocument();
  expect(line(/Target: 100/)).toBeInTheDocument();
});

it('[REQ-034] shows a negative value against a target', () => {
  render(<KpiTile data={result(-5)} target={0} />);
  expect(line('5 below target')).toBeInTheDocument();
});

it('[REQ-076] the change line carries no colour class that would mean good or bad', () => {
  render(<KpiTile data={result(112, [[100]])} compareTo="previous_period" />);
  const className = line('+12%').className;
  expect(className).not.toMatch(/success|error|warning/);
});

it('[REQ-076] keeps the drill-down button, with its visible value in the accessible name, next to the change', async () => {
  const onDrill = vi.fn();
  const { container } = render(
    <KpiTile data={result(112, [[100]])} compareTo="previous_period" target={100} onDrill={onDrill} />,
  );
  const button = screen.getByRole('button', { name: /^112/ });
  await userEvent.click(button);
  expect(onDrill).toHaveBeenCalledOnce();
  expect((await axe(container, { rules: { region: { enabled: false } } })).violations).toEqual([]);
});

it('[REQ-034] the period is named in words next to the change', () => {
  render(<KpiTile data={result(112, [[100]])} compareTo="previous_year" />);
  expect(line(/vs same period last year/)).toBeInTheDocument();
});

it('[REQ-034] a small change that rounds to 0% shows the absolute change', () => {
  render(<KpiTile data={result(100.03, [[100]])} compareTo="previous_period" />);
  expect(line('+0.03')).toBeInTheDocument();
  expect(screen.queryByText(/%/)).toBeNull();
});

it('[REQ-034] a change that rounds to 0 in both forms reads "No change"', () => {
  render(<KpiTile data={result(1000.001, [[1000]])} compareTo="previous_period" />);
  expect(line('No change')).toBeInTheDocument();
});

it('[REQ-034] says to set a date range when the API could not build the comparison', () => {
  render(<KpiTile data={{ ...result(10, null), compareNeedsRange: true }} compareTo="previous_period" />);
  expect(line(/Set a date range to compare/)).toBeInTheDocument();
  expect(screen.queryByText(/No data for the comparison period/)).toBeNull();
});

it('[REQ-034] says the metric has no comparison period when the API drops the comparison', () => {
  render(<KpiTile data={{ ...result(10, null), compareNotSupported: true }} compareTo="previous_period" />);
  expect(line(/This metric has no comparison period/)).toBeInTheDocument();
});
