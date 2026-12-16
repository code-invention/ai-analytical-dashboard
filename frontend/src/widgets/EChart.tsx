import { useEffect, useRef } from 'react';
import { BarChart, LineChart } from 'echarts/charts';
import { AriaComponent, GridComponent, LegendComponent, TooltipComponent } from 'echarts/components';
import * as echarts from 'echarts/core';
import { SVGRenderer } from 'echarts/renderers';
import { chartColors, chartTextStyle } from '@/lib/theme';
import { columnLabel } from '@/strings';
import { rowKey, type QueryResult } from './types';

echarts.use([LineChart, BarChart, GridComponent, LegendComponent, TooltipComponent, AriaComponent, SVGRenderer]);

const SYMBOLS = ['circle', 'rect', 'triangle', 'diamond', 'pin', 'arrow'];
const MAX_DESCRIBED_POINTS = 20;
const HEIGHT = 360;
// The width before the layout is known, and in a test, where no layout exists.
const FALLBACK_WIDTH = 560;
// From this number of categories on, the names turn and shorten, so that each bar keeps its name.
const MANY_CATEGORIES = 7;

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

export function buildOption(type: 'line' | 'bar', data: QueryResult, label: string): echarts.EChartsCoreOption {
  const series = data.columns.slice(1).map(columnLabel);
  const text = chartTextStyle();
  const many = data.rows.length >= MANY_CATEGORIES;
  return {
    animation: false,
    textStyle: text.textStyle,
    // Decal patterns keep series apart without colour (REQ-076).
    color: chartColors(),
    aria: { enabled: true, decal: { show: true }, label: { description: describe(label, data) } },
    tooltip: { trigger: 'axis', ...text.tooltip },
    // ECharts 6 moved the legend to the bottom and changed the grid margins and added outerBoundsMode (shrinks the grid for wide labels); keep the v5 layout.
    legend: { show: series.length > 1, top: 0, ...text.legend },
    // Fixed margins: the chart takes the width of its widget, and a share of that width is too much on a wide one.
    grid: {
      left: 64,
      right: 72,
      top: series.length > 1 ? 56 : 24,
      bottom: many ? 112 : 40,
      outerBoundsMode: 'none',
    },
    xAxis: {
      type: 'category',
      axisTick: { show: true, alignWithLabel: true },
      data: data.rows.map((r) => String(r[0] ?? '')),
      name: columnLabel(data.columns[0]),
      ...text.xAxis,
      axisLabel: {
        ...text.xAxis.axisLabel,
        // The tooltip shows the full name of a shortened label.
        ...(many && { rotate: 40, interval: 0, hideOverlap: true, width: 150, overflow: 'truncate' }),
      },
    },
    yAxis: { type: 'value', ...text.yAxis },
    series: series.map((name, i) => ({
      name,
      type,
      symbol: SYMBOLS[i % SYMBOLS.length],
      symbolSize: 4,
      barMaxWidth: 48,
      data: data.rows.map((r) => r[i + 1]),
    })),
  };
}

export default function EChart({
  type,
  data,
  label,
  onSelect,
}: {
  type: 'line' | 'bar';
  data: QueryResult;
  label: string;
  // A mouse click on a bar; the keyboard path is the value buttons next to the chart.
  onSelect?: (selected: string, label?: string) => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  // In a ref: a new callback from the host must not re-create the chart.
  const select = useRef(onSelect);
  useEffect(() => {
    select.current = onSelect;
  });
  const clickable = !!onSelect;
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const size = () => ({ width: el.clientWidth || FALLBACK_WIDTH, height: HEIGHT });
    const chart = echarts.init(el, undefined, { renderer: 'svg', ...size() });
    chart.setOption(buildOption(type, data, label));
    if (clickable)
      chart.on('click', (p) => {
        const key = rowKey(data, p.dataIndex);
        if (key !== undefined) select.current?.(key, String(data.rows[p.dataIndex]?.[0] ?? key));
      });
    // The chart follows the width of its widget: a resized widget or a narrower window.
    const observer = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(() => chart.resize(size()));
    observer?.observe(el);
    return () => {
      observer?.disconnect();
      chart.dispose();
    };
  }, [type, data, label, clickable]);
  return <div ref={ref} role="img" aria-label={label} style={{ width: '100%', height: HEIGHT }} />;
}
