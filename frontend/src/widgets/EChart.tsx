import { useEffect, useRef } from 'react';
import { BarChart, LineChart, PieChart } from 'echarts/charts';
import { AriaComponent, GridComponent, LegendComponent, TooltipComponent } from 'echarts/components';
import * as echarts from 'echarts/core';
import { SVGRenderer } from 'echarts/renderers';
import { chartColors, chartSurfaces, chartTextStyle } from '@/lib/theme';
import { columnLabel } from '@/strings';
import { rowKey, type Cell, type QueryResult } from './types';

echarts.use([
  LineChart,
  BarChart,
  PieChart,
  GridComponent,
  LegendComponent,
  TooltipComponent,
  AriaComponent,
  SVGRenderer,
]);

export type ChartType = 'line' | 'bar' | 'area' | 'donut';
// The `options` of a widget spec that a chart reads. They change a bar chart with two or more series.
export interface ChartOptions {
  stacked?: boolean;
  horizontal?: boolean;
}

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
// A donut shows at most this number of parts: one colour each. More parts fold into the last one.
export const MAX_SLICES = 6;
export const OTHER = 'Other';
// Below this width the legend of a donut moves under the ring.
const DONUT_NARROW = 520;
// The height of one row of the legend of a donut.
const DONUT_LEGEND_ROW = 24;
// The width of the names of a horizontal bar chart with two or more series: as in a ranked list.
const NAME_WIDTH = 176;
// The space between a name and the start of its bar.
const NAME_GAP = 16;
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

// The parts of a donut: the rows with a value above zero, in the order of the API, so a part keeps
// its colour. With more rows than colours, the smallest rows fold into "Other", which comes last.
export function donutSlices(data: QueryResult): { name: string; value: number }[] {
  const parts = data.rows.flatMap((r) => (typeof r[1] === 'number' && r[1] > 0 ? [{ name: String(r[0] ?? ''), value: r[1] }] : []));
  if (parts.length <= MAX_SLICES) return parts;
  const kept = new Set([...parts].sort((a, b) => b.value - a.value).slice(0, MAX_SLICES - 1));
  const rest = parts.filter((p) => !kept.has(p)).reduce((sum, p) => sum + p.value, 0);
  return [...parts.filter((p) => kept.has(p)), { name: OTHER, value: rest }];
}

// A ring shows shares of one whole, so every value must be zero or above, and one above zero.
const donutFits = (data: QueryResult) =>
  data.rows.every((r) => typeof r[1] !== 'number' || r[1] >= 0) && data.rows.some((r) => typeof r[1] === 'number' && r[1] > 0);

// A bar chart with one series is a ranked list; with more series it is a column chart. A donut
// whose values cannot be shares of a whole (a value below zero) shows as a ranked list too.
export const isRanked = (type: ChartType, data: QueryResult) =>
  (type === 'bar' && data.columns.length === 2) || (type === 'donut' && !donutFits(data));

// The row index of each bar, top to bottom. Named things sort by value; anything else keeps the order of the API.
export function rankOrder(data: QueryResult): number[] {
  const order = data.rows.map((_, i) => i);
  if (!RANKED_DIMENSIONS.has(data.columns[0] ?? '')) return order;
  const value = (i: number) => (typeof data.rows[i]?.[1] === 'number' ? (data.rows[i]?.[1] as number) : -Infinity);
  return order.sort((a, b) => value(b) - value(a) || a - b);
}

export const rankedHeight = (rows: number) => rows * RANK_ROW + 2 * RANK_PADDING;
const rankedMaxHeight = (rows: number) => rows * RANK_ROW_MAX + 2 * RANK_PADDING;
// A horizontal chart that stands alone grows with its rows: each row holds `bars` bars and a gap.
export const horizontalHeight = (rows: number, bars: number) => Math.max(HEIGHT, 72 + rows * (bars * 14 + 14));

interface TooltipParam {
  name: string;
  seriesName: string;
  value: Cell;
  color: string;
}

// The tooltip is HTML: every name comes from the data, so every name is escaped.
// `total`: the whole of which the first value is a share. `sum`: add a row with the sum of the values (a stack).
function tooltipHtml(params: TooltipParam[], total: number | null, sum = false): string {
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
  const values = params.flatMap((p) => (typeof p.value === 'number' ? [p.value] : []));
  const whole =
    sum && values.length > 1
      ? `<div class="chart-tooltip-row"><span>Total</span><span class="chart-tooltip-value">${full.format(values.reduce((a, b) => a + b, 0))}</span></div>`
      : '';
  return `<div class="chart-tooltip-title">${escapeHtml(first?.name ?? '')}</div>${rows}${part}${whole}`;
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
          width: RANK_NAME_WIDTH - NAME_GAP,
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
        axisLabel: { ...text.rowValue, align: 'right', margin: RANK_VALUE_WIDTH },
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

function plotOption(
  type: 'line' | 'bar' | 'area',
  data: QueryResult,
  base: echarts.EChartsCoreOption,
  options: ChartOptions,
): echarts.EChartsCoreOption {
  const series = data.columns.slice(1).map(columnLabel);
  const text = chartTextStyle();
  const surfaces = chartSurfaces();
  const bar = type === 'bar';
  const single = series.length === 1;
  // An area chart with two or more series is a stack: it shows a total and its parts over time.
  const stacked = !single && (type === 'area' || (bar && options.stacked === true));
  const horizontal = bar && options.horizontal === true;
  const many = bar && !horizontal && data.rows.length >= MANY_CATEGORIES;
  const numbers = (row: Cell[]) => row.slice(1).filter((v): v is number => typeof v === 'number');
  // The value axis of a stack ends at the largest total, not at the largest part.
  const max = Math.max(0, ...data.rows.flatMap((r) => (stacked ? [numbers(r).reduce((a, b) => a + b, 0)] : numbers(r))));
  // In a stack, the part that ends the bar of a row has the rounded end: the last series with a value above zero.
  const ends = data.rows.map((r) => r.slice(1).reduce<number>((last, v, i) => (typeof v === 'number' && v > 0 ? i : last), -1));
  const round = horizontal ? [0, 4, 4, 0] : [4, 4, 0, 0];
  const names = {
    type: 'category',
    boundaryGap: bar,
    data: data.rows.map((r) => String(r[0] ?? '')),
    ...text.xAxis,
  };
  const values = {
    type: 'value',
    splitNumber: 4,
    ...text.yAxis,
    axisLabel: { ...text.yAxis.axisLabel, formatter: axisNumber(max) },
  };
  return {
    ...base,
    tooltip: {
      ...text.tooltip,
      trigger: 'axis',
      className: 'chart-tooltip',
      axisPointer: bar
        ? { type: 'shadow', shadowStyle: { color: surfaces.band } }
        : { type: 'line', lineStyle: { color: surfaces.pointer, width: 1, type: 'solid' } },
      formatter: (params: TooltipParam[]) => tooltipHtml(params, null, stacked),
    },
    // ECharts 6 moved the legend to the bottom and changed the grid margins and added outerBoundsMode (shrinks the grid for wide labels); keep the v5 layout.
    legend: { show: !single, top: 0, left: 0, icon: 'roundRect', itemWidth: 10, itemHeight: 10, itemGap: 16, ...text.legend },
    // Fixed margins: the chart takes the width of its widget, and a share of that width is too much on a wide one.
    grid: {
      left: horizontal ? NAME_WIDTH : 56,
      // A line ends on the right edge of the grid: the last axis label needs half of its width beside it.
      right: bar && !horizontal ? 16 : 28,
      top: single ? 12 : 40,
      bottom: many ? 96 : 32,
      outerBoundsMode: 'none',
    },
    ...(horizontal
      ? {
          xAxis: values,
          // The first row of the result is the top bar. The tooltip shows the full name of a shortened one.
          // A name is body text, as in a ranked list, not an axis figure.
          yAxis: { ...names, inverse: true, axisLabel: { ...text.rowLabel, width: NAME_WIDTH - NAME_GAP, overflow: 'truncate' } },
        }
      : {
          xAxis: {
            ...names,
            axisLabel: {
              ...text.xAxis.axisLabel,
              hideOverlap: true,
              // The tooltip shows the full name of a shortened label.
              ...(many && { rotate: 40, interval: 0, width: 132, overflow: 'truncate' }),
            },
          },
          yAxis: values,
        }),
    series: series.map((name, i) => ({
      name,
      type: bar ? 'bar' : 'line',
      ...(stacked && { stack: 'total' }),
      ...(bar
        ? {
            data: stacked
              ? data.rows.map((r, row) => ({ value: r[i + 1], itemStyle: { borderRadius: ends[row] === i ? round : 0 } }))
              : data.rows.map((r) => r[i + 1]),
            barMaxWidth: 24,
            barGap: '12%',
            // The parts of a stack touch: a line in the surface colour on each part keeps them apart.
            itemStyle: stacked ? { borderColor: surfaces.surface, borderWidth: 1 } : { borderRadius: round },
            emphasis: { focus: 'series' },
          }
        : {
            data: data.rows.map((r) => r[i + 1]),
            symbol: SYMBOLS[i % SYMBOLS.length],
            // A point is 8 px with a ring in the surface colour, so it stays clear where lines cross.
            symbolSize: 8,
            // The edges of a stack carry the values: points on every layer would crowd it.
            showSymbol: !stacked && data.rows.length <= MAX_POINTS_SHOWN,
            itemStyle: { borderColor: surfaces.surface, borderWidth: 2 },
            lineStyle: { width: 2, join: 'round', cap: 'round' },
            emphasis: { focus: 'series', scale: 1.25 },
            // The fill of an area chart. The edge of a layer keeps the full colour.
            ...(type === 'area' && { areaStyle: { opacity: 0.28 } }),
            // One line gets a light wash down to the axis; more lines would hide each other.
            ...(single && type === 'line' && {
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
          }),
    })),
  };
}

// A ring of at most six parts, with the total in its centre. The legend names each part with its share,
// so no part depends on its colour alone; the table view has the exact values.
function donutOption(data: QueryResult, base: echarts.EChartsCoreOption): echarts.EChartsCoreOption {
  const text = chartTextStyle();
  const surfaces = chartSurfaces();
  const slices = donutSlices(data);
  const total = slices.reduce((sum, s) => sum + s.value, 0);
  const shares = new Map(slices.map((s) => [s.name, share.format(s.value / total)]));
  // The total is the label of the first part, set in the centre: it moves with the ring in every layout.
  const centre = {
    show: true,
    position: 'center',
    formatter: `{total|${(Math.abs(total) >= 10_000 ? compact : full).format(total)}}\n{name|Total}`,
    rich: {
      total: text.centreValue,
      name: text.centreLabel,
    },
  };
  return {
    baseOption: {
      ...base,
      tooltip: {
        ...text.tooltip,
        trigger: 'item',
        className: 'chart-tooltip',
        formatter: (p: TooltipParam) => tooltipHtml([{ ...p, seriesName: columnLabel(data.columns[1] ?? '') }], total),
      },
      legend: {
        orient: 'vertical',
        // Beside the ring, not on the far edge of a wide widget.
        left: '58%',
        top: 'middle',
        icon: 'roundRect',
        itemWidth: 10,
        itemHeight: 10,
        itemGap: DONUT_LEGEND_ROW - 14,
        ...text.legend,
        formatter: (name: string) => `${name}  ${shares.get(name) ?? ''}`,
      },
      series: [
        {
          name: columnLabel(data.columns[1] ?? ''),
          type: 'pie',
          // The ring has the part of the widget that the legend leaves free; its radius counts in that part.
          left: 0,
          right: '42%',
          top: 0,
          bottom: 0,
          radius: ['46%', '72%'],
          // The order of the API, clockwise from the top: a sort by value would give a part a new colour.
          startAngle: 90,
          avoidLabelOverlap: false,
          label: { show: false },
          labelLine: { show: false },
          itemStyle: { borderColor: surfaces.surface, borderWidth: 2, borderRadius: 4 },
          emphasis: { scale: true, scaleSize: 4 },
          // The sixth colour of the palette is a grey: "Other" is always the sixth part.
          data: slices.map((s, i) => (i === 0 ? { ...s, label: centre } : s)),
        },
      ],
    },
    media: [
      {
        // A narrow widget: the ring takes the width, the legend is a list below it.
        query: { maxWidth: DONUT_NARROW },
        option: {
          legend: { left: 'center', top: 'auto', bottom: 0 },
          series: [{ right: 0, bottom: slices.length * DONUT_LEGEND_ROW + 8 }],
        },
      },
    ],
  };
}

export function buildOption(
  type: ChartType,
  data: QueryResult,
  label: string,
  clickable = false,
  options: ChartOptions = {},
): echarts.EChartsCoreOption {
  const text = chartTextStyle();
  const ranked = isRanked(type, data);
  const base: echarts.EChartsCoreOption = {
    animation: false,
    textStyle: text.textStyle,
    color: chartColors(),
    // Decal patterns keep series apart without colour (REQ-076). One series has nothing to tell apart; the
    // parts of a donut are told apart like series.
    aria: {
      enabled: true,
      decal: { show: !ranked && (type === 'donut' || data.columns.length > 2) },
      label: { description: describe(label, data) },
    },
  };
  if (ranked) return rankedOption(data, base, clickable);
  return type === 'donut' ? donutOption(data, base) : plotOption(type, data, base, options);
}

export default function EChart({
  type,
  data,
  label,
  onSelect,
  fill = false,
  options,
}: {
  type: ChartType;
  data: QueryResult;
  label: string;
  // The `options` of the widget spec: stacked or horizontal bars.
  options?: ChartOptions;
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
  // As two values: a new object with the same options must not re-create the chart.
  const stacked = options?.stacked === true;
  const horizontal = options?.horizontal === true;
  const rows = data.rows.length;
  // A chart that stands alone has a fixed height; a ranked or horizontal chart is as high as its rows.
  const bars = stacked ? 1 : data.columns.length - 1;
  const tall = type === 'bar' && horizontal && !ranked ? horizontalHeight(rows, bars) : HEIGHT;
  const fixed = fill ? null : ranked ? rankedHeight(rows) : tall;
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
    chart.setOption(buildOption(type, data, label, clickable, { stacked, horizontal }));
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
  }, [type, data, label, clickable, fixed, ranked, rows, stacked, horizontal]);
  if (fixed !== null) return <div ref={ref} role="img" aria-label={label} style={{ width: '100%', height: fixed }} />;
  return (
    // The drawing sits in an absolute layer: its own height must not keep the widget from getting smaller.
    // A line or column chart always fits its widget; a ranked chart keeps the height of its rows and scrolls.
    <div className="relative min-h-0 flex-1" style={ranked ? { minHeight: rankedHeight(rows) } : undefined}>
      <div ref={ref} role="img" aria-label={label} className="absolute inset-0" />
    </div>
  );
}
