import { useEffect, useRef } from 'react';
import { BarChart, LineChart } from 'echarts/charts';
import { AriaComponent, GridComponent, LegendComponent, TooltipComponent } from 'echarts/components';
import * as echarts from 'echarts/core';
import { SVGRenderer } from 'echarts/renderers';
import { chartColors, chartSurfaces, chartTextStyle } from '@/lib/theme';
import { columnLabel } from '@/strings';
import { rowKey, type Cell, type QueryResult } from './types';

echarts.use([LineChart, BarChart, GridComponent, LegendComponent, TooltipComponent, AriaComponent, SVGRenderer]);

const SYMBOLS = ['circle', 'rect', 'triangle', 'diamond', 'pin', 'arrow'];
const MAX_DESCRIBED_POINTS = 20;
// The height of a chart that stands alone (a chat answer); in a dashboard widget the chart fills the widget.
const HEIGHT = 300;
// The width before the layout is known, and in a test, where no layout exists.
const FALLBACK_WIDTH = 560;
// From this number of categories on, the names of a grouped bar chart turn and shorten, so that each group keeps its name.
const MANY_CATEGORIES = 7;
// A line shows its points up to this number of categories; a longer line shows a point on hover only.
const MAX_POINTS_SHOWN = 31;
// A ranked bar: one row per value, with the name on the left and the figure on the right.
const RANK_ROW = 34;
// In a widget with room to spare, the rows spread out up to this height each.
const RANK_ROW_MAX = 52;
const RANK_BAR = 12;
const RANK_NAME_WIDTH = 176;
const RANK_VALUE_WIDTH = 76;
const RANK_PADDING = 6;
// Dimensions that name a thing, not a point in time: their bars sort by value, largest first.
const RANKED_DIMENSIONS = new Set(['team', 'person', 'project', 'client']);

const full = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 });
const compact = new Intl.NumberFormat('en-US', { notation: 'compact', maximumFractionDigits: 1 });
const share = new Intl.NumberFormat('en-US', { style: 'percent', maximumFractionDigits: 1 });
// An axis counts in full under 10,000 and in short form from there on, one style per axis.
const axisNumber = (max: number) => (value: number) => (Math.abs(max) >= 10_000 ? compact : full).format(value);

const escapeHtml = (text: string) =>
  text.replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c] ?? c);

// ECharts' generated text also reads out the category index ("is 0, 100"), so we write the description ourselves.
function describe(label: string, data: QueryResult): string {
  const shown = data.rows.slice(0, MAX_DESCRIBED_POINTS);
  const more = data.rows.length - shown.length;
  const parts = data.columns.slice(1).map((name, i) => {
    const points = shown.map((r) => `${r[0] ?? ''} ${r[i + 1] ?? ''}`.trim()).join(', ');
    return `${columnLabel(name)}: ${points}${more > 0 ? `, and ${more} more` : ''}`;
  });
  return [label, ...parts].join('. ');
}

// A bar chart with one series is a ranked list; with more series it is a grouped column chart.
export const isRanked = (type: 'line' | 'bar', data: QueryResult) => type === 'bar' && data.columns.length === 2;

// The row index of each bar, top to bottom. Named things sort by value; anything else keeps the order of the API.
export function rankOrder(data: QueryResult): number[] {
  const order = data.rows.map((_, i) => i);
  if (!RANKED_DIMENSIONS.has(data.columns[0] ?? '')) return order;
  const value = (i: number) => (typeof data.rows[i]?.[1] === 'number' ? (data.rows[i]?.[1] as number) : -Infinity);
  return order.sort((a, b) => value(b) - value(a) || a - b);
}

export const rankedHeight = (rows: number) => rows * RANK_ROW + 2 * RANK_PADDING;
const rankedMaxHeight = (rows: number) => rows * RANK_ROW_MAX + 2 * RANK_PADDING;

interface TooltipParam {
  name: string;
  seriesName: string;
  value: Cell;
  color: string;
}

// The tooltip is HTML: every name comes from the data, so every name is escaped.
function tooltipHtml(params: TooltipParam[], total: number | null): string {
  const rows = params
    .map((p) => {
      const value = typeof p.value === 'number' ? full.format(p.value) : '';
      return `<div class="chart-tooltip-row"><span class="chart-tooltip-dot" style="background:${p.color}"></span><span>${escapeHtml(p.seriesName)}</span><span class="chart-tooltip-value">${value}</span></div>`;
    })
    .join('');
  const first = params[0];
  const part =
    total && first && typeof first.value === 'number' && first.value >= 0
      ? `<div class="chart-tooltip-row"><span>Share of total</span><span class="chart-tooltip-value">${share.format(first.value / total)}</span></div>`
      : '';
  return `<div class="chart-tooltip-title">${escapeHtml(first?.name ?? '')}</div>${rows}${part}`;
}

function rankedOption(data: QueryResult, base: echarts.EChartsCoreOption, clickable: boolean): echarts.EChartsCoreOption {
  const text = chartTextStyle();
  const surfaces = chartSurfaces();
  const [color = surfaces.strong] = chartColors();
  const order = rankOrder(data);
  const values = order.map((i) => data.rows[i]?.[1] ?? null);
  const numbers = values.filter((v): v is number => typeof v === 'number');
  // A share needs a whole: every value zero or above, and a sum above zero.
  const sum = numbers.reduce((a, b) => a + b, 0);
  const total = numbers.length > 0 && numbers.every((v) => v >= 0) && sum > 0 ? sum : null;
  const hidden = { axisLine: { show: false }, axisTick: { show: false }, splitLine: { show: false } };
  return {
    ...base,
    legend: { show: false, top: 0, ...text.legend },
    tooltip: {
      ...text.tooltip,
      trigger: 'axis',
      className: 'chart-tooltip',
      axisPointer: { type: 'shadow', shadowStyle: { color: surfaces.band } },
      formatter: (params: TooltipParam[]) => tooltipHtml(params, total),
    },
    grid: {
      left: RANK_NAME_WIDTH,
      right: RANK_VALUE_WIDTH,
      top: RANK_PADDING,
      bottom: RANK_PADDING,
      outerBoundsMode: 'none',
    },
    xAxis: { type: 'value', show: false, min: (v: { min: number }) => Math.min(0, v.min) },
    yAxis: [
      {
        type: 'category',
        inverse: true,
        ...hidden,
        data: order.map((i) => String(data.rows[i]?.[0] ?? '')),
        // The names start at the left edge of the widget; the tooltip shows the full name of a shortened one.
        axisLabel: {
          ...text.rowLabel,
          align: 'left',
          margin: RANK_NAME_WIDTH,
          width: RANK_NAME_WIDTH - 16,
          overflow: 'truncate',
        },
      },
      {
        // The figure of each row, right-aligned in one column: a second category axis that only carries text.
        type: 'category',
        inverse: true,
        position: 'right',
        ...hidden,
        data: values.map((v) => (typeof v === 'number' ? full.format(v) : '')),
        axisLabel: { ...text.yAxis.axisLabel, color: surfaces.primary, fontSize: 12, fontWeight: 500, align: 'right', margin: RANK_VALUE_WIDTH },
      },
    ],
    series: [
      {
        name: columnLabel(data.columns[1] ?? ''),
        type: 'bar',
        data: values,
        barWidth: RANK_BAR,
        cursor: clickable ? 'pointer' : 'default',
        // Square at the baseline, rounded at the data end.
        itemStyle: { color, borderRadius: [0, 4, 4, 0] },
        showBackground: true,
        backgroundStyle: { color: surfaces.track, borderRadius: [0, 4, 4, 0] },
        emphasis: { itemStyle: { color: surfaces.strong } },
      },
    ],
  };
}

function plotOption(type: 'line' | 'bar', data: QueryResult, base: echarts.EChartsCoreOption): echarts.EChartsCoreOption {
  const series = data.columns.slice(1).map(columnLabel);
  const text = chartTextStyle();
  const surfaces = chartSurfaces();
  const many = type === 'bar' && data.rows.length >= MANY_CATEGORIES;
  const single = series.length === 1;
  const max = Math.max(0, ...data.rows.flatMap((r) => r.slice(1).filter((v): v is number => typeof v === 'number')));
  return {
    ...base,
    tooltip: {
      ...text.tooltip,
      trigger: 'axis',
      className: 'chart-tooltip',
      axisPointer:
        type === 'line'
          ? { type: 'line', lineStyle: { color: surfaces.pointer, width: 1, type: 'solid' } }
          : { type: 'shadow', shadowStyle: { color: surfaces.band } },
      formatter: (params: TooltipParam[]) => tooltipHtml(params, null),
    },
    // ECharts 6 moved the legend to the bottom and changed the grid margins and added outerBoundsMode (shrinks the grid for wide labels); keep the v5 layout.
    legend: { show: !single, top: 0, left: 0, icon: 'roundRect', itemWidth: 10, itemHeight: 10, itemGap: 16, ...text.legend },
    // Fixed margins: the chart takes the width of its widget, and a share of that width is too much on a wide one.
    grid: {
      left: 56,
      // A line ends on the right edge of the grid: the last axis label needs half of its width beside it.
      right: type === 'line' ? 28 : 16,
      top: single ? 12 : 40,
      bottom: many ? 96 : 32,
      outerBoundsMode: 'none',
    },
    xAxis: {
      type: 'category',
      boundaryGap: type === 'bar',
      data: data.rows.map((r) => String(r[0] ?? '')),
      ...text.xAxis,
      axisLabel: {
        ...text.xAxis.axisLabel,
        hideOverlap: true,
        // The tooltip shows the full name of a shortened label.
        ...(many && { rotate: 40, interval: 0, width: 132, overflow: 'truncate' }),
      },
    },
    yAxis: {
      type: 'value',
      splitNumber: 4,
      ...text.yAxis,
      axisLabel: { ...text.yAxis.axisLabel, formatter: axisNumber(max) },
    },
    series: series.map((name, i) => ({
      name,
      type,
      data: data.rows.map((r) => r[i + 1]),
      ...(type === 'line'
        ? {
            symbol: SYMBOLS[i % SYMBOLS.length],
            // A point is 8 px with a ring in the surface colour, so it stays clear where lines cross.
            symbolSize: 8,
            showSymbol: data.rows.length <= MAX_POINTS_SHOWN,
            itemStyle: { borderColor: surfaces.surface, borderWidth: 2 },
            lineStyle: { width: 2, join: 'round', cap: 'round' },
            emphasis: { focus: 'series', scale: 1.25 },
            // One line gets a light wash down to the axis; more lines would hide each other.
            ...(single && {
              areaStyle: {
                color: {
                  type: 'linear',
                  x: 0,
                  y: 0,
                  x2: 0,
                  y2: 1,
                  colorStops: [
                    { offset: 0, color: surfaces.areaFrom },
                    { offset: 1, color: surfaces.areaTo },
                  ],
                },
              },
            }),
          }
        : {
            barMaxWidth: 24,
            barGap: '12%',
            itemStyle: { borderRadius: [4, 4, 0, 0] },
            emphasis: { focus: 'series' },
          }),
    })),
  };
}

export function buildOption(type: 'line' | 'bar', data: QueryResult, label: string, clickable = false): echarts.EChartsCoreOption {
  const text = chartTextStyle();
  const base: echarts.EChartsCoreOption = {
    animation: false,
    textStyle: text.textStyle,
    color: chartColors(),
    // Decal patterns keep series apart without colour (REQ-076). One series has nothing to tell apart.
    aria: { enabled: true, decal: { show: data.columns.length > 2 }, label: { description: describe(label, data) } },
  };
  return isRanked(type, data) ? rankedOption(data, base, clickable) : plotOption(type, data, base);
}

export default function EChart({
  type,
  data,
  label,
  onSelect,
  fill = false,
}: {
  type: 'line' | 'bar';
  data: QueryResult;
  label: string;
  // A mouse click on a bar; the keyboard path is the value buttons next to the chart.
  onSelect?: (selected: string, label?: string) => void;
  // In a dashboard widget: the chart takes the height that the widget has left.
  fill?: boolean;
}) {
  const ref = useRef<HTMLDivElement>(null);
  // In a ref: a new callback from the host must not re-create the chart.
  const select = useRef(onSelect);
  useEffect(() => {
    select.current = onSelect;
  });
  const clickable = !!onSelect;
  const ranked = isRanked(type, data);
  const rows = data.rows.length;
  // A chart that stands alone has a fixed height; a ranked chart is as high as its rows.
  const fixed = fill ? null : ranked ? rankedHeight(rows) : HEIGHT;
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const height = () => {
      if (fixed !== null) return fixed;
      // In a widget a ranked chart spreads its rows over the free height, up to a limit; a long list scrolls.
      if (ranked) return Math.min(Math.max(el.clientHeight, rankedHeight(rows)), rankedMaxHeight(rows));
      return el.clientHeight || HEIGHT;
    };
    const size = () => ({ width: el.clientWidth || FALLBACK_WIDTH, height: height() });
    const chart = echarts.init(el, undefined, { renderer: 'svg', ...size() });
    chart.setOption(buildOption(type, data, label, clickable));
    if (clickable) {
      const order = isRanked(type, data) ? rankOrder(data) : null;
      chart.on('click', (p) => {
        const index = order ? (order[p.dataIndex] ?? p.dataIndex) : p.dataIndex;
        const key = rowKey(data, index);
        if (key !== undefined) select.current?.(key, String(data.rows[index]?.[0] ?? key));
      });
    }
    // The chart follows the size of its widget: a resized widget or a narrower window.
    const observer = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(() => chart.resize(size()));
    observer?.observe(el);
    return () => {
      observer?.disconnect();
      chart.dispose();
    };
  }, [type, data, label, clickable, fixed, ranked, rows]);
  if (fixed !== null) return <div ref={ref} role="img" aria-label={label} style={{ width: '100%', height: fixed }} />;
  return (
    // The drawing sits in an absolute layer: its own height must not keep the widget from getting smaller.
    // A line or column chart always fits its widget; a ranked chart keeps the height of its rows and scrolls.
    <div className="relative min-h-0 flex-1" style={ranked ? { minHeight: rankedHeight(rows) } : undefined}>
      <div ref={ref} role="img" aria-label={label} className="absolute inset-0" />
    </div>
  );
}
