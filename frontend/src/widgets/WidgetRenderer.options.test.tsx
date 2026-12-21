import { render, screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import type { WidgetSpec } from '@/generated/widget-spec';

// The chart is replaced: the tests read what the widget gives to it.
vi.mock('./EChart', () => ({
  default: ({ type, label, options }: { type: string; label: string; options?: unknown }) => (
    <div role="img" aria-label={label} data-type={type} data-options={JSON.stringify(options)} />
  ),
}));

import { WidgetRenderer } from './WidgetRenderer';

const data = {
  columns: ['month', 'won', 'lost'],
  rows: [
    ['Jan', 4, 1],
    ['Feb', 6, 2],
  ],
};
const spec = (type: WidgetSpec['type'], options?: WidgetSpec['options']): WidgetSpec => ({
  spec_version: 1,
  type,
  title: 'Deals',
  query: { ai_query: true },
  options,
});

it.each([
  ['area', 'Area chart: Deals'],
  ['donut', 'Donut chart: Deals'],
] as const)('[REQ-024] [REQ-076] shows a widget of type %s as a chart with its name', async (type, name) => {
  render(<WidgetRenderer spec={spec(type)} data={data} />);
  expect(await screen.findByRole('img', { name })).toHaveAttribute('data-type', type);
  // The table view has the exact values of every chart form.
  expect(screen.getByRole('button', { name: 'Show as table' })).toBeInTheDocument();
});

it('[REQ-024] gives the stacked and horizontal options of the spec to the chart', async () => {
  render(<WidgetRenderer spec={spec('bar', { stacked: true, horizontal: true })} data={data} />);
  const chart = await screen.findByRole('img', { name: 'Bar chart: Deals' });
  expect(JSON.parse(chart.dataset.options ?? '')).toEqual({ stacked: true, horizontal: true });
});

it('[REQ-024] reads an option as set only when its value is true', async () => {
  render(<WidgetRenderer spec={spec('bar', { stacked: 'yes', unit: 'h' })} data={data} />);
  const chart = await screen.findByRole('img', { name: 'Bar chart: Deals' });
  expect(JSON.parse(chart.dataset.options ?? '')).toEqual({ stacked: false, horizontal: false });
});

it.each(['area', 'donut'] as const)('[REQ-024] shows the loading state of a widget of type %s', (type) => {
  render(<WidgetRenderer spec={spec(type)} data={{ columns: [], rows: [] }} status="loading" />);
  expect(screen.getByRole('status')).toHaveTextContent('Loading');
});
