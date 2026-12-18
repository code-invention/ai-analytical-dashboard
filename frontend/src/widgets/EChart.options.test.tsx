import { render, screen } from '@testing-library/react';
import { beforeEach, expect, it, vi } from 'vitest';

const init = vi.fn();
const setOption = vi.fn();

// A fake chart: the tests read what EChart gives to ECharts.
vi.mock('echarts/core', async (original) => ({
  ...(await original<typeof import('echarts/core')>()),
  init: (...args: unknown[]) => {
    init(...args);
    return { setOption, dispose: vi.fn(), resize: vi.fn(), on: vi.fn() };
  },
}));

import EChart, { horizontalHeight } from './EChart';

// Hours per client for two teams: synthetic values.
const data = {
  columns: ['client', 'platform', 'design'],
  rows: Array.from({ length: 12 }, (_, i) => [`Client ${i}`, 10 + i, 5]),
};
const series = () => (setOption.mock.lastCall?.[0] as { series: { stack?: string }[] }).series;

beforeEach(() => {
  init.mockClear();
  setOption.mockClear();
});

it('[REQ-024] the options of the spec reach the chart', () => {
  render(<EChart type="bar" data={data} label="Bars" options={{ stacked: true }} />);
  expect(series().map((s) => s.stack)).toEqual(['total', 'total']);
});

it('[REQ-024] a chart without options is a grouped chart of the fixed height', () => {
  render(<EChart type="bar" data={data} label="Bars" />);
  expect(series().every((s) => s.stack === undefined)).toBe(true);
  expect(screen.getByRole('img', { name: 'Bars' })).toHaveStyle({ height: '300px' });
});

it('[REQ-024] a horizontal chart that stands alone is as high as its rows need', () => {
  const { rerender } = render(<EChart type="bar" data={data} label="Bars" options={{ horizontal: true }} />);
  expect(screen.getByRole('img', { name: 'Bars' })).toHaveStyle({ height: `${horizontalHeight(12, 2)}px` });
  // A stack has one bar for each row, so it needs less height.
  rerender(<EChart type="bar" data={data} label="Bars" options={{ horizontal: true, stacked: true }} />);
  expect(screen.getByRole('img', { name: 'Bars' })).toHaveStyle({ height: `${horizontalHeight(12, 1)}px` });
});

it('[REQ-024] a new options object with the same values does not build the chart again', () => {
  const { rerender } = render(<EChart type="bar" data={data} label="Bars" options={{ stacked: true }} />);
  rerender(<EChart type="bar" data={data} label="Bars" options={{ stacked: true }} />);
  expect(init).toHaveBeenCalledTimes(1);
  rerender(<EChart type="bar" data={data} label="Bars" options={{ stacked: false }} />);
  expect(init).toHaveBeenCalledTimes(2);
});
