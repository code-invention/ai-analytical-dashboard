import { useEffect, useRef } from 'react';
import { BarChart, LineChart } from 'echarts/charts';
import { AriaComponent, GridComponent, LegendComponent, TooltipComponent } from 'echarts/components';
import * as echarts from 'echarts/core';
import { SVGRenderer } from 'echarts/renderers';
import { chartColors, chartTextStyle } from '@/lib/theme';
import type { QueryResult } from './types';

echarts.use([LineChart, BarChart, GridComponent, LegendComponent, TooltipComponent, AriaComponent, SVGRenderer]);

const SYMBOLS = ['circle', 'rect', 'triangle', 'diamond', 'pin', 'arrow'];
const MAX_DESCRIBED_POINTS = 20;
const SIZE = { width: 560, height: 320 };

// ECharts' generated text also reads out the category index ("is 0, 100"), so we write the description ourselves.
function describe(label: string, data: QueryResult): string {
  const shown = data.rows.slice(0, MAX_DESCRIBED_POINTS);
  const more = data.rows.length - shown.length;
  const parts = data.columns.slice(1).map((name, i) => {
    const points = shown.map((r) => `${r[0] ?? ''} ${r[i + 1] ?? ''}`.trim()).join(', ');
    return `${name}: ${points}${more > 0 ? `, and ${more} more` : ''}`;
  });
  return [label, ...parts].join('. ');
}

export function buildOption(type: 'line' | 'bar', data: QueryResult, label: string): echarts.EChartsCoreOption {
  const series = data.columns.slice(1);
  const text = chartTextStyle();
  return {
    animation: false,
    textStyle: text.textStyle,
    // Decal patterns keep series apart without colour (REQ-076).
    color: chartColors(),
    aria: { enabled: true, decal: { show: true }, label: { description: describe(label, data) } },
    tooltip: { trigger: 'axis', ...text.tooltip },
    // ECharts 6 moved the legend to the bottom and changed the grid margins and added outerBoundsMode (shrinks the grid for wide labels); keep the v5 layout.
    legend: { show: series.length > 1, top: 0, ...text.legend },
    grid: { left: '10%', right: '10%', top: 60, bottom: 70, outerBoundsMode: 'none' },
    xAxis: {
      type: 'category',
      axisTick: { show: true },
      data: data.rows.map((r) => String(r[0] ?? '')),
      name: data.columns[0],
      ...text.xAxis,
    },
    yAxis: { type: 'value', ...text.yAxis },
    series: series.map((name, i) => ({
      name,
      type,
      symbol: SYMBOLS[i % SYMBOLS.length],
      symbolSize: 4,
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
  onSelect?: (selected: string) => void;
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
    const chart = echarts.init(el, undefined, { renderer: 'svg', ...SIZE });
    chart.setOption(buildOption(type, data, label));
    if (clickable)
      chart.on('click', (p) => {
        const value = data.rows[p.dataIndex]?.[0];
        if (value != null && value !== '') select.current?.(String(value));
      });
    return () => chart.dispose();
  }, [type, data, label, clickable]);
  return <div ref={ref} role="img" aria-label={label} style={SIZE} />;
}
