import { describe, expect, it } from 'vitest';
import { buildOption, donutSlices, horizontalHeight, isRanked, MAX_SLICES, OTHER } from './EChart';
import type { QueryResult } from './types';

// Hours per month for three teams: synthetic values.
const months: QueryResult = {
  columns: ['month', 'platform', 'design', 'sales'],
  rows: [
    ['Jan', 6000, 3000, 2000],
    ['Feb', 5000, 0, 4500],
    ['Mar', 4000, 2500, 0],
  ],
};
const one: QueryResult = { columns: ['month', 'hours'], rows: months.rows.map((r) => r.slice(0, 2)) };

interface Part {
  value: number;
  itemStyle: { borderRadius: number | number[] };
}
interface Plot {
  aria: { decal: { show: boolean } };
  legend: { show: boolean };
  grid: { left: number; right: number };
  xAxis: { type: string; axisLabel: { formatter?: (v: number) => string } };
  yAxis: { type: string; inverse?: boolean; data?: string[]; axisLabel: { formatter?: (v: number) => string; width?: number } };
  tooltip: { formatter: (p: { name: string; seriesName: string; value: number; color: string }[]) => string };
  series: {
    name: string;
    type: string;
    stack?: string;
    showSymbol?: boolean;
    areaStyle?: { opacity?: number; color?: unknown };
    itemStyle: { borderRadius?: number[]; borderWidth?: number };
    data: (number | Part)[];
  }[];
}
const plot = (...args: Parameters<typeof buildOption>) => buildOption(...args) as unknown as Plot;
const tip = (option: Plot) =>
  option.tooltip.formatter(option.series.map((s) => ({ name: 'Jan', seriesName: s.name, value: 1, color: '#000' })));

describe('area chart', () => {
  it('[REQ-024] an area chart with one series is a line with a filled area', () => {
    const option = plot('area', one, 'label');
    expect(option.series).toHaveLength(1);
    expect(option.series[0]).toMatchObject({ type: 'line', showSymbol: true });
    expect(option.series[0]?.stack).toBeUndefined();
    expect(option.series[0]?.areaStyle).toEqual({ opacity: 0.28 });
    // A line chart with one series keeps its light wash.
    expect(plot('line', one, 'label').series[0]?.areaStyle?.color).toBeDefined();
    expect(option.legend.show).toBe(false);
  });

  it('[REQ-024] an area chart with more series is a stack: the axis ends at the largest total', () => {
    const option = plot('area', months, 'label');
    expect(option.series.map((s) => s.stack)).toEqual(['total', 'total', 'total']);
    expect(option.series.every((s) => s.type === 'line' && s.areaStyle?.opacity === 0.28 && s.showSymbol === false)).toBe(true);
    // No part reaches 10,000, the total of January does: the axis counts in the short form.
    expect(option.yAxis.axisLabel.formatter?.(11000)).toBe('11K');
    expect(plot('line', months, 'label').yAxis.axisLabel.formatter?.(11000)).toBe('11,000');
    expect(option.legend.show).toBe(true);
  });

  it('[REQ-076] the tooltip of a stack adds the total; a line chart shows the series only', () => {
    expect(tip(plot('area', months, 'label'))).toContain('<span>Total</span><span class="chart-tooltip-value">3</span>');
    expect(tip(plot('line', months, 'label'))).not.toContain('Total');
  });
});

describe('stacked and horizontal bars', () => {
  it('[REQ-024] stacks the series of a bar chart only when the spec asks for it', () => {
    expect(plot('bar', months, 'label').series.every((s) => s.stack === undefined)).toBe(true);
    const stacked = plot('bar', months, 'label', false, { stacked: true });
    expect(stacked.series.map((s) => s.stack)).toEqual(['total', 'total', 'total']);
    expect(stacked.yAxis.axisLabel.formatter?.(11000)).toBe('11K');
    expect(tip(stacked)).toContain('Total');
    // The option does not change a line chart.
    expect(plot('line', months, 'label', false, { stacked: true }).series.every((s) => s.stack === undefined)).toBe(true);
  });

  it('[REQ-076] a stack keeps its parts apart and rounds only the end of each bar', () => {
    const stacked = plot('bar', months, 'label', false, { stacked: true });
    expect(stacked.series.every((s) => s.itemStyle.borderWidth === 1)).toBe(true);
    const radius = (series: number, row: number) => (stacked.series[series]?.data[row] as Part).itemStyle.borderRadius;
    // January ends with Sales, February too; March ends with Design, because Sales has no hours.
    expect([radius(0, 0), radius(1, 0), radius(2, 0)]).toEqual([0, 0, [4, 4, 0, 0]]);
    expect([radius(1, 1), radius(2, 1)]).toEqual([0, [4, 4, 0, 0]]);
    expect([radius(1, 2), radius(2, 2)]).toEqual([[4, 4, 0, 0], 0]);
  });

  it('[REQ-024] a horizontal bar chart puts the names on the left, the first row on top', () => {
    const option = plot('bar', months, 'label', false, { horizontal: true });
    expect(option.xAxis.type).toBe('value');
    expect(option.yAxis).toMatchObject({ type: 'category', inverse: true, data: ['Jan', 'Feb', 'Mar'] });
    expect(option.grid.left).toBe(176);
    expect(option.yAxis.axisLabel.width).toBe(160);
    expect(option.series[0]?.itemStyle.borderRadius).toEqual([0, 4, 4, 0]);
    const both = plot('bar', months, 'label', false, { horizontal: true, stacked: true });
    expect((both.series[2]?.data[0] as Part).itemStyle.borderRadius).toEqual([0, 4, 4, 0]);
  });

  it('[REQ-024] a horizontal chart that stands alone grows with its rows', () => {
    expect(horizontalHeight(3, 3)).toBe(300);
    expect(horizontalHeight(12, 3)).toBe(72 + 12 * 56);
    expect(horizontalHeight(12, 1)).toBe(72 + 12 * 28);
  });

  it('[REQ-024] a bar chart with one series stays a ranked list, with or without the options', () => {
    expect(isRanked('bar', one)).toBe(true);
    const option = buildOption('bar', one, 'label', false, { stacked: true, horizontal: true }) as {
      yAxis: { data: string[] }[];
      series: { stack?: string }[];
    };
    // The ranked list has a name axis and a figure axis.
    expect(option.yAxis).toHaveLength(2);
    expect(option.series[0]?.stack).toBeUndefined();
  });
});

interface Donut {
  baseOption: {
    aria: { decal: { show: boolean } };
    legend: { formatter: (name: string) => string; orient: string };
    tooltip: { formatter: (p: { name: string; seriesName: string; value: number; color: string }) => string };
    series: {
      type: string;
      right: string;
      label: { show: boolean };
      data: { name: string; value: number; label?: { position: string; formatter: string } }[];
    }[];
  };
  media: { query: { maxWidth: number }; option: { legend: { bottom: number }; series: { right: number; bottom: number }[] } }[];
}
const stages: QueryResult = {
  columns: ['stage', 'open_deals'],
  rows: [
    ['Lead', 40],
    ['Qualified', 30],
    ['Proposal', 20],
    ['Won', 10],
  ],
};

describe('donut chart', () => {
  it('[REQ-024] shows the parts of one whole in the order of the result, with the total in the centre', () => {
    const { baseOption: option, media } = buildOption('donut', stages, 'label') as unknown as Donut;
    expect(option.series[0]).toMatchObject({ type: 'pie', label: { show: false } });
    expect(option.series[0]?.data.map((d) => [d.name, d.value])).toEqual([
      ['Lead', 40],
      ['Qualified', 30],
      ['Proposal', 20],
      ['Won', 10],
    ]);
    // The total is the one label of the ring, in its centre.
    const labels = option.series[0]?.data.flatMap((d) => (d.label ? [d.label] : []));
    expect(labels).toEqual([expect.objectContaining({ position: 'center', formatter: '{total|100}\n{name|Total}' })]);
    // Wide: the legend is beside the ring. Narrow: the ring takes the width, above a legend of four rows.
    expect(option.series[0]?.right).toBe('42%');
    expect(option.legend.orient).toBe('vertical');
    expect(media[0]).toMatchObject({ query: { maxWidth: 520 }, option: { legend: { bottom: 0 }, series: [{ right: 0, bottom: 104 }] } });
  });

  it('[REQ-076] names each part with its share, so no part depends on its colour', () => {
    const { baseOption: option } = buildOption('donut', stages, 'label') as unknown as Donut;
    expect(option.legend.formatter('Lead')).toBe('Lead  40%');
    expect(option.legend.formatter('Won')).toBe('Won  10%');
    expect(option.aria.decal.show).toBe(true);
    const html = option.tooltip.formatter({ name: '<b>Lead</b>', seriesName: '', value: 40, color: '#000' });
    expect(html).toContain('&lt;b&gt;Lead&lt;/b&gt;');
    // The row of the tooltip names the measure: the heading of the value column.
    expect(html).toContain('<span>Open deals</span>');
    expect(html).toContain('<span>Share of total</span><span class="chart-tooltip-value">40%</span>');
  });

  it('[REQ-024] folds the smallest parts into "Other" when there are more parts than colours', () => {
    const rows = [['A', 5], ['B', 50], ['C', 1], ['D', 20], ['E', 2], ['F', 10], ['G', 30], ['H', 3]];
    const slices = donutSlices({ columns: ['client', 'hours'], rows });
    expect(slices).toHaveLength(MAX_SLICES);
    // The five largest parts keep the order of the result; C, E and H fold into the last part.
    expect(slices).toEqual([
      { name: 'A', value: 5 },
      { name: 'B', value: 50 },
      { name: 'D', value: 20 },
      { name: 'F', value: 10 },
      { name: 'G', value: 30 },
      { name: OTHER, value: 6 },
    ]);
    expect(donutSlices({ columns: ['client', 'hours'], rows: rows.slice(0, 6) }).map((s) => s.name)).toEqual(['A', 'B', 'C', 'D', 'E', 'F']);
  });

  it('[REQ-024] leaves a part with no value out of the ring', () => {
    const slices = donutSlices({ columns: ['stage', 'deals'], rows: [['Lead', 4], ['Lost', 0], ['Open', null], ['Won', 6]] });
    expect(slices.map((s) => s.name)).toEqual(['Lead', 'Won']);
  });

  it('[REQ-024] shows values that are no shares of a whole as a ranked list', () => {
    const mixed = { columns: ['team', 'margin'], rows: [['A', -5], ['B', 10]] };
    expect(isRanked('donut', mixed)).toBe(true);
    expect(isRanked('donut', { columns: ['team', 'margin'], rows: [['A', 0], ['B', 0]] })).toBe(true);
    expect(isRanked('donut', stages)).toBe(false);
    const option = buildOption('donut', mixed, 'label') as { yAxis?: { data: string[] }[]; baseOption?: unknown };
    expect(option.baseOption).toBeUndefined();
    expect(option.yAxis?.[0]?.data).toEqual(['B', 'A']);
  });
});
