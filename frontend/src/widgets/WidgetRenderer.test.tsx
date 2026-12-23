import { vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import type { WidgetSpec } from '@/generated/widget-spec';
import { buildOption, isRanked, rankedHeight, rankOrder } from './EChart';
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

  it('[REQ-025] shows "Export CSV" on a table widget only when the host passes global filters', () => {
    const rows = { columns: ['A'], rows: [['x']] };
    const { rerender } = render(<WidgetRenderer spec={spec('table')} data={rows} globalFilters={{}} />);
    expect(screen.getByRole('button', { name: 'Export CSV' })).toBeInTheDocument();
    rerender(<WidgetRenderer spec={spec('table')} data={rows} />);
    expect(screen.queryByRole('button', { name: 'Export CSV' })).toBeNull();
  });

  it('[REQ-024] shows a KPI value with a text target status', () => {
    render(
      <WidgetRenderer
        spec={spec('kpi', { ...baseQuery, target: 200 })}
        data={{ columns: ['Metric', 'Value'], rows: [['x', 1234.5]] }}
      />,
    );
    expect(screen.getByText('1,234.5')).toBeInTheDocument();
    expect(screen.getByText('1,034.5 above target')).toBeInTheDocument();
    expect(screen.getByText(/Target: 200/)).toBeInTheDocument();
  });

  it.each([
    [50, '50 below target'],
    [100, 'On target'],
  ])('[REQ-076] states the target status as text for value %i', (value, text) => {
    render(
      <WidgetRenderer spec={spec('kpi', { ...baseQuery, target: 100 })} data={{ columns: ['V'], rows: [[value]] }} />,
    );
    expect(screen.getByText(new RegExp(text))).toBeInTheDocument();
  });

  it('[REQ-024] shows the "No data yet" empty state for an empty KPI or table', () => {
    const empty = { columns: ['A'], rows: [] };
    const { unmount } = render(<WidgetRenderer spec={spec('kpi')} data={empty} />);
    expect(screen.getByRole('heading', { name: 'No data yet' })).toBeInTheDocument();
    expect(screen.getByText('This widget has no data for the selected filters.')).toBeInTheDocument();
    unmount();
    render(<WidgetRenderer spec={spec('table')} data={empty} />);
    expect(screen.getByRole('heading', { name: 'No data yet' })).toBeInTheDocument();
  });

  it('[REQ-024] adds the not-connected sentence when the host reports an unconnected source', () => {
    render(<WidgetRenderer spec={spec('table')} data={{ columns: ['A'], rows: [] }} notConnected />);
    expect(screen.getByText(/The source is not connected yet\./)).toBeInTheDocument();
  });

  it.each(['kpi', 'table', 'line', 'bar'] as const)('[REQ-024] shows a %s skeleton while loading', (type) => {
    render(<WidgetRenderer spec={spec(type)} data={{ columns: [], rows: [] }} status="loading" />);
    expect(screen.getByRole('status')).toHaveAttribute('aria-busy', 'true');
    expect(screen.getByText('Loading the widget data')).toBeInTheDocument();
    expect(screen.queryByText('No data yet')).not.toBeInTheDocument();
  });

  it('[REQ-024] shows the error state and runs the query again on Retry', async () => {
    const onRetry = vi.fn();
    render(<WidgetRenderer spec={spec('kpi')} data={{ columns: [], rows: [] }} status="error" onRetry={onRetry} />);
    expect(screen.getByRole('alert')).toHaveTextContent('Could not load this widget');
    await userEvent.setup().click(screen.getByRole('button', { name: 'Retry' }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it('[REQ-024] shows no Retry button in the error state without onRetry', () => {
    render(<WidgetRenderer spec={spec('kpi')} data={{ columns: [], rows: [] }} status="error" />);
    expect(screen.getByRole('alert')).toHaveTextContent('Could not load this widget');
    expect(screen.queryByRole('button', { name: 'Retry' })).not.toBeInTheDocument();
  });

  it('[REQ-034] [REQ-076] shows a success badge, the unit label and the target for a KPI above target', () => {
    render(
      <WidgetRenderer
        spec={spec('kpi', { ...baseQuery, target: 1200 })}
        data={{ columns: ['Metric', 'Hours'], rows: [['x', 1234.5]] }}
      />,
    );
    expect(screen.getByText('1,234.5')).toBeInTheDocument();
    expect(screen.getByText('34.5 above target').className).toContain('bg-success-bg');
    expect(screen.getByText(/Hours · Target: 1,200/)).toBeInTheDocument();
  });

  it('[REQ-076] aligns numeric table columns right in the mono font', () => {
    render(<WidgetRenderer spec={spec('table')} data={{ columns: ['Name', 'Hours'], rows: [['Ada', 12]] }} />);
    expect(screen.getByRole('columnheader', { name: 'Hours' }).className).toContain('text-right');
    expect(screen.getByRole('cell', { name: '12' }).className).toContain('font-mono');
    expect(screen.getByRole('cell', { name: 'Ada' }).className).not.toContain('text-right');
  });

  it('[REQ-076] styles the chart with subtle gridlines, mono muted axis labels and the legend on top', () => {
    const option = buildOption('bar', data, 'label') as {
      legend: { top: number };
      yAxis: {
        splitLine: { lineStyle: { color: string } };
        axisLabel: { fontFamily: string; color: string };
      };
      tooltip: { borderColor: string };
    };
    const css = (v: string) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
    expect(option.yAxis.splitLine.lineStyle.color).toBe(css('--border-subtle'));
    expect(option.yAxis.axisLabel.fontFamily).toBe(css('--font-mono'));
    expect(option.yAxis.axisLabel.color).toBe(css('--text-muted'));
    expect(option.tooltip.borderColor).toBe(css('--border-default'));
    expect(option.legend.top).toBe(0);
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

  it('[REQ-024] pins the layout so an ECharts upgrade does not move the legend or grid', () => {
    const option = buildOption('bar', data, 'label') as {
      legend: { top: number };
      grid: Record<string, unknown>;
      series: { barMaxWidth: number }[];
    };
    expect(option.legend.top).toBe(0);
    expect(option.grid).toEqual({ left: 56, right: 16, top: 40, bottom: 32, outerBoundsMode: 'none' });
    // A bar is at most 24 px wide; a point of a line is 8 px.
    expect(option.series.every((x) => x.barMaxWidth === 24)).toBe(true);
    const line = buildOption('line', data, 'label') as { grid: { right: number }; series: { symbolSize: number }[] };
    expect(line.grid.right).toBe(28);
    expect(line.series.every((x) => x.symbolSize === 8)).toBe(true);
  });

  it('[REQ-024] shows a bar chart with one series as ranked rows: largest first, name left, figure right', () => {
    const people: QueryResult = {
      columns: ['person', 'hours'],
      rows: Array.from({ length: 12 }, (_, i): [string, number] => [`Person with a long name ${i}`, i]),
    };
    const option = buildOption('bar', people, 'label') as {
      legend: { show: boolean };
      xAxis: { show: boolean };
      yAxis: { data: string[]; axisLabel: Record<string, unknown> }[];
      series: { name: string; data: number[]; barWidth: number }[];
    };
    // A person, team, project or client sorts by value; the API order is alphabetical.
    expect(option.yAxis[0]?.data.slice(0, 2)).toEqual(['Person with a long name 11', 'Person with a long name 10']);
    expect(option.yAxis[0]?.axisLabel).toMatchObject({ align: 'left', overflow: 'truncate' });
    expect(option.yAxis[1]?.data.slice(0, 2)).toEqual(['11', '10']);
    expect(option.series[0]?.data.slice(0, 2)).toEqual([11, 10]);
    // The API column names show as headings: "Hours".
    expect(option.series.map((x) => x.name)).toEqual(['Hours']);
    // One series needs no legend and no value axis.
    expect(option.legend.show).toBe(false);
    expect(option.xAxis.show).toBe(false);
    expect(isRanked('bar', people)).toBe(true);
    expect(isRanked('line', people)).toBe(false);
    expect(rankedHeight(12)).toBeGreaterThan(rankedHeight(3));
  });

  it('[REQ-024] keeps the API order for a ranked chart whose first column is not a named thing', () => {
    const months: QueryResult = { columns: ['month', 'hours'], rows: [['2026-01', 5], ['2026-02', 9], ['2026-03', 7]] };
    expect(rankOrder(months)).toEqual([0, 1, 2]);
    // The stages of a pipeline keep their order: a sort by value would hide where the deals stop.
    expect(rankOrder({ columns: ['stage', 'open_deals'], rows: [['Lead', 2], ['Offer', 7], ['Contract', 4]] })).toEqual([0, 1, 2]);
    expect(rankOrder({ columns: ['team', 'hours'], rows: [['A', 5], ['B', 9], ['C', null]] })).toEqual([1, 0, 2]);
  });

  it('[REQ-024] turns and shortens the names of a grouped chart with many bars', () => {
    const grouped: QueryResult = {
      columns: ['person', 'hours', 'deals'],
      rows: Array.from({ length: 12 }, (_, i): [string, number, number] => [`Person with a long name ${i}`, i, i * 2]),
    };
    const many = buildOption('bar', grouped, 'label') as {
      grid: { top: number; bottom: number };
      xAxis: { axisLabel: Record<string, unknown> };
      series: { name: string }[];
    };
    const few = buildOption('bar', { ...grouped, rows: grouped.rows.slice(0, 3) }, 'label') as typeof many;
    expect(many.xAxis.axisLabel).toMatchObject({ rotate: 40, interval: 0, overflow: 'truncate' });
    expect(many.grid).toMatchObject({ top: 40, bottom: 96 });
    expect(few.xAxis.axisLabel.rotate).toBeUndefined();
    expect(few.grid).toMatchObject({ bottom: 32 });
    expect(many.series.map((x) => x.name)).toEqual(['Hours', 'Deals']);
  });

  it('[REQ-076] shows decal patterns only when a chart has more than one series', () => {
    const one = buildOption('line', { columns: ['Month', 'Revenue'], rows: data.rows.map((r) => r.slice(0, 2)) }, 'label') as {
      aria: { decal: { show: boolean } };
      legend: { show: boolean };
      series: { areaStyle?: unknown }[];
    };
    expect(one.aria.decal.show).toBe(false);
    expect(one.legend.show).toBe(false);
    // One line gets the light wash down to the axis.
    expect(one.series[0]?.areaStyle).toBeDefined();
    const two = buildOption('line', data, 'label') as typeof one;
    expect(two.legend.show).toBe(true);
    expect(two.series[0]?.areaStyle).toBeUndefined();
  });

  it('[REQ-076] the tooltip escapes every name from the data and shows the share of a ranked bar', () => {
    type Tip = { tooltip: { formatter: (p: { name: string; seriesName: string; value: unknown; color: string }[]) => string } };
    const teams: QueryResult = { columns: ['team', 'hours'], rows: [['<b>Core</b>', 30], ['Mobile', 10]] };
    const ranked = buildOption('bar', teams, 'label') as Tip & { xAxis: { min: (v: { min: number }) => number } };
    const html = ranked.tooltip.formatter([{ name: '<b>Core</b>', seriesName: 'Hours & more', value: 30, color: 'blue' }]);
    expect(html).toContain('&lt;b&gt;Core&lt;/b&gt;');
    expect(html).toContain('Hours &amp; more');
    expect(html).not.toContain('<b>');
    expect(html).toContain('Share of total');
    expect(html).toContain('75%');
    // The value axis starts at zero, or below it when a value is negative.
    expect(ranked.xAxis.min({ min: 3 })).toBe(0);
    expect(ranked.xAxis.min({ min: -5 })).toBe(-5);

    // A share needs a whole: with a negative value there is none.
    const mixed = buildOption('bar', { columns: ['team', 'hours'], rows: [['A', -5], ['B', 10]] }, 'label') as Tip;
    expect(mixed.tooltip.formatter([{ name: 'B', seriesName: 'Hours', value: 10, color: 'blue' }])).not.toContain('Share of total');

    const plot = buildOption('line', data, 'label') as Tip;
    const lines = plot.tooltip.formatter([
      { name: 'Jan', seriesName: 'Revenue', value: 1200.5, color: 'blue' },
      { name: 'Jan', seriesName: 'Costs', value: null, color: 'teal' },
    ]);
    expect(lines).toContain('1,200.5');
    expect(lines).not.toContain('Share of total');
    expect(plot.tooltip.formatter([])).toContain('chart-tooltip-title');
  });

  it('[REQ-024] the value axis counts in full under 10,000 and in short form from there on', () => {
    type Axis = { yAxis: { axisLabel: { formatter: (v: number) => string } } };
    const small = buildOption('line', data, 'label') as Axis;
    expect(small.yAxis.axisLabel.formatter(1200)).toBe('1,200');
    const large = buildOption('line', { columns: ['Month', 'Revenue'], rows: [['Jan', 1_250_000]] }, 'label') as Axis;
    expect(large.yAxis.axisLabel.formatter(1_200_000)).toBe('1.2M');
  });

  it('[REQ-024] keeps the plot area for large values and a long axis name', async () => {
    const wide: QueryResult = {
      columns: ['A very long category axis name for the month', 'Revenue'],
      rows: [
        ['Jan', 1200000],
        ['Feb', 1250000],
      ],
    };
    render(<WidgetRenderer spec={spec('line')} data={wide} />);
    const chart = await screen.findByRole('img');
    // First gridline spans the pinned plot area: 56px from the left to 28px from the right of the 560px test width.
    expect(chart.querySelector('svg path[stroke]')?.getAttribute('d')).toMatch(/^M56 [\d.]+L532 /);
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
      yAxis: { data: string[] }[];
    };
    expect(option.aria.label.description).toContain('and 5 more');
    expect(option.aria.label.description).not.toContain('P21');
    expect(option.aria.label.description).not.toContain('null');
    expect(option.yAxis[0]?.data[0]).toBe('');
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

  it('[REQ-024] shows the empty state instead of empty axes for an empty chart', () => {
    render(<WidgetRenderer spec={spec('bar')} data={{ columns: ['Month', 'Revenue'], rows: [] }} />);
    expect(screen.getByText('No data yet')).toBeInTheDocument();
    expect(screen.queryByRole('img')).not.toBeInTheDocument();
  });

  it.each(['kpi', 'table', 'line', 'bar'] as const)('[REQ-076] has no axe violations for a %s', async (type) => {
    const { container } = render(<WidgetRenderer spec={spec(type, { ...baseQuery, target: 100 })} data={data} />);
    if (isChart(type)) await screen.findByRole('img');
    expect((await axe(container, noRegionRule)).violations).toEqual([]);
  });
});

describe('WidgetRenderer updating cue', () => {
  it('[REQ-076] updating keeps the result, shows the cue and sets aria-busy', () => {
    render(<WidgetRenderer spec={spec('table')} data={data} updating />);
    const section = screen.getByRole('region', { name: 'Sample metric' });
    expect(section).toHaveAttribute('aria-busy', 'true');
    expect(screen.getByText('Updating…')).toBeInTheDocument();
    expect(screen.getByText('Feb')).toBeInTheDocument();
  });

  it('[REQ-076] without updating there is no cue and no aria-busy', () => {
    render(<WidgetRenderer spec={spec('table')} data={data} />);
    expect(screen.getByRole('region', { name: 'Sample metric' })).not.toHaveAttribute('aria-busy');
    expect(screen.queryByText('Updating…')).not.toBeInTheDocument();
  });

  it('[REQ-076] an error state shows no cue even if updating is set', () => {
    render(<WidgetRenderer spec={spec('table')} data={data} status="error" updating />);
    expect(screen.queryByText('Updating…')).not.toBeInTheDocument();
    expect(screen.getByRole('region', { name: 'Sample metric' })).not.toHaveAttribute('aria-busy');
  });
});
