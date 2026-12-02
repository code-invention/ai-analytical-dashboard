import { vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import type { WidgetSpec } from '@/generated/widget-spec';
import { buildOption } from './EChart';
import { chartColors } from '@/lib/theme';
import { WidgetRenderer } from './WidgetRenderer';
import type { QueryResult } from './types';

const data: QueryResult = {
  columns: ['Month', 'Revenue', 'Costs'],
  rows: [
    ['Jan', 100, 60],
    ['Feb', 120, 70],
    ['Mar', 90, 65],
  ],
};
const baseQuery = { metric: 'sample' };
const spec = (type: WidgetSpec['type'], query: WidgetSpec['query'] = baseQuery): WidgetSpec => ({
  spec_version: 1,
  type,
  title: 'Sample metric',
  query,
});
const isChart = (type: string) => type === 'line' || type === 'bar';
const noRegionRule = { rules: { region: { enabled: false } } };

// A dashboard cell and a chat message container around the same component.
function Containers({ w, d }: { w: WidgetSpec; d: QueryResult }) {
  return (
    <>
      <div data-testid="dashboard-cell" className="grid">
        <WidgetRenderer spec={w} data={d} />
      </div>
      <div data-testid="chat-message">
        <WidgetRenderer spec={w} data={d} />
      </div>
    </>
  );
}

// React and ECharts ids differ per instance; strip them before comparing.
const normalized = (id: string) =>
  screen
    .getByTestId(id)
    .innerHTML.replace(/ id="[^"]*"| aria-labelledby="[^"]*"| _echarts_instance_="[^"]*"|zr\d+-[a-z]+/g, '');

describe('WidgetRenderer', () => {
  it.each(['kpi', 'table', 'line', 'bar'] as const)(
    '[REQ-024] renders a %s identically in a dashboard cell and a chat message',
    async (type) => {
      render(<Containers w={spec(type)} d={data} />);
      if (isChart(type)) await screen.findAllByRole('img');
      expect(normalized('dashboard-cell')).toBe(normalized('chat-message'));
      expect(normalized('chat-message')).toMatchSnapshot();
    },
  );

  it('[REQ-024] shows a KPI value with a text target status', () => {
    render(
      <WidgetRenderer
        spec={spec('kpi', { ...baseQuery, target: 200 })}
        data={{ columns: ['Metric', 'Value'], rows: [['x', 1234.5]] }}
      />,
    );
    expect(screen.getByText('1,234.5')).toBeInTheDocument();
    expect(screen.getByText(/Target: 200 \(Above target\)/)).toBeInTheDocument();
  });

  it.each([
    [50, 'Below target'],
    [100, 'On target'],
  ])('[REQ-076] states the target status as text for value %i', (value, text) => {
    render(
      <WidgetRenderer spec={spec('kpi', { ...baseQuery, target: 100 })} data={{ columns: ['V'], rows: [[value]] }} />,
    );
    expect(screen.getByText(new RegExp(text))).toBeInTheDocument();
  });

  it('[REQ-024] shows "No data" for an empty KPI or table', () => {
    const empty = { columns: ['A'], rows: [] };
    const { unmount } = render(<WidgetRenderer spec={spec('kpi')} data={empty} />);
    expect(screen.getByText('No data')).toBeInTheDocument();
    unmount();
    render(<WidgetRenderer spec={spec('table')} data={empty} />);
    expect(screen.getByText('No data')).toBeInTheDocument();
  });

  it('[REQ-024] renders a table with headers and rows', () => {
    render(<WidgetRenderer spec={spec('table')} data={{ columns: ['A', 'B'], rows: [['x', null]] }} />);
    expect(screen.getByRole('columnheader', { name: 'A' })).toBeInTheDocument();
    expect(screen.getByRole('cell', { name: 'x' })).toBeInTheDocument();
  });

  it('[REQ-076] gives the chart an accessible name', async () => {
    render(<WidgetRenderer spec={spec('line')} data={data} />);
    expect(await screen.findByRole('img', { name: /Line chart: Sample metric/ })).toBeInTheDocument();
  });

  it('[REQ-076] toggles a chart to a table and back with a pressed button', async () => {
    const user = userEvent.setup();
    render(<WidgetRenderer spec={spec('bar')} data={data} />);
    await screen.findByRole('img', { name: /Bar chart/ });
    await user.click(screen.getByRole('button', { name: 'Show as table' }));
    expect(screen.getByRole('table', { name: 'Sample metric' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Show as table' })).toHaveAttribute('aria-pressed', 'true');
    await user.click(screen.getByRole('button', { name: 'Show as table' }));
    expect(screen.getByRole('button', { name: 'Show as table' })).toHaveAttribute('aria-pressed', 'false');
    expect(await screen.findByRole('img', { name: /Bar chart/ })).toBeInTheDocument();
  });

  it('[REQ-076] enables ECharts aria, decal patterns and distinct symbols per series', () => {
    const option = buildOption('line', data, 'label') as {
      aria: { enabled: boolean; decal: { show: boolean } };
      series: { symbol: string }[];
    };
    expect(option.aria.enabled).toBe(true);
    expect(option.aria.decal.show).toBe(true);
    expect(new Set(option.series.map((x) => x.symbol)).size).toBe(2);
  });

  it('[REQ-024] pins the v5 layout so an ECharts upgrade does not move the legend or grid', () => {
    const option = buildOption('bar', data, 'label') as {
      legend: { top: number };
      grid: { top: number; bottom: number };
      series: { symbolSize: number }[];
    };
    expect(option.legend.top).toBe(0);
    expect(option.grid).toMatchObject({ top: 60, bottom: 70 });
    expect(option.series.every((x) => x.symbolSize === 4)).toBe(true);
  });

  it('[REQ-024] keeps the v5 plot area for large values and a long axis name', async () => {
    const wide: QueryResult = {
      columns: ['A very long category axis name for the month', 'Revenue'],
      rows: [
        ['Jan', 1200000],
        ['Feb', 1250000],
      ],
    };
    render(<WidgetRenderer spec={spec('line')} data={wide} />);
    const chart = await screen.findByRole('img');
    // First gridline spans the pinned plot area: left 10% (56px) to right 90% (504px).
    expect(chart.querySelector('svg path[stroke]')?.getAttribute('d')).toMatch(/^M56 [\d.]+L504 /);
  });

  it('[REQ-076] puts the chart name and the data in the aria-label', async () => {
    render(<WidgetRenderer spec={spec('line')} data={data} />);
    const chart = await screen.findByRole('img');
    const label = chart.getAttribute('aria-label') ?? '';
    expect(label).toContain('Line chart: Sample metric');
    expect(label).toContain('Revenue: Jan 100, Feb 120, Mar 90');
    expect(label).toContain('Costs: Jan 60, Feb 70, Mar 65');
    expect(label).not.toContain('0, 100');
  });

  it('[REQ-076] caps the described points and renders a null x value as blank, not "null"', () => {
    const rows = Array.from({ length: 25 }, (_, i): [string | null, number] => [i === 0 ? null : `P${i}`, i]);
    const option = buildOption('bar', { columns: ['X', 'Y'], rows }, 'Bar chart: T') as {
      aria: { label: { description: string } };
      xAxis: { data: string[] };
    };
    expect(option.aria.label.description).toContain('and 5 more');
    expect(option.aria.label.description).not.toContain('P21');
    expect(option.aria.label.description).not.toContain('null');
    expect(option.xAxis.data[0]).toBe('');
  });

  it('[REQ-076] hides the table toggle when a chart has no rows', () => {
    render(<WidgetRenderer spec={spec('line')} data={{ columns: ['Month', 'Revenue'], rows: [] }} />);
    expect(screen.queryByRole('button')).not.toBeInTheDocument();
  });

  it('[REQ-076] keeps distinct keys for duplicate column names', () => {
    const err = vi.spyOn(console, 'error').mockImplementation(() => {});
    render(<WidgetRenderer spec={spec('table')} data={{ columns: ['A', 'A'], rows: [[1, 2]] }} />);
    expect(err).not.toHaveBeenCalled();
    err.mockRestore();
  });

  it('[REQ-076] uses series colours with at least 3:1 contrast on bg-surface', () => {
    const lum = (hex: string) => {
      const [r, g, b] = [1, 3, 5].map((i) => {
        const c = parseInt(hex.slice(i, i + 2), 16) / 255;
        return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
      });
      return 0.2126 * r + 0.7152 * g + 0.0722 * b;
    };
    const surface = lum(getComputedStyle(document.documentElement).getPropertyValue('--bg-surface').trim());
    for (const color of chartColors()) expect((surface + 0.05) / (lum(color) + 0.05)).toBeGreaterThanOrEqual(3);
  });

  it('[REQ-024] shows "No data" instead of empty axes for an empty chart', () => {
    render(<WidgetRenderer spec={spec('bar')} data={{ columns: ['Month', 'Revenue'], rows: [] }} />);
    expect(screen.getByText('No data')).toBeInTheDocument();
    expect(screen.queryByRole('img')).not.toBeInTheDocument();
  });

  it.each(['kpi', 'table', 'line', 'bar'] as const)('[REQ-076] has no axe violations for a %s', async (type) => {
    const { container } = render(<WidgetRenderer spec={spec(type, { ...baseQuery, target: 100 })} data={data} />);
    if (isChart(type)) await screen.findByRole('img');
    expect((await axe(container, noRegionRule)).violations).toEqual([]);
  });
});
