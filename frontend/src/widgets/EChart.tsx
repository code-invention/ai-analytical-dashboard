import { useEffect, useRef } from 'react';
import { BarChart, LineChart } from 'echarts/charts';
import { AriaComponent, GridComponent, LegendComponent, TooltipComponent } from 'echarts/components';
import * as echarts from 'echarts/core';
import { SVGRenderer } from 'echarts/renderers';
import type { QueryResult } from './types';

echarts.use([LineChart, BarChart, GridComponent, LegendComponent, TooltipComponent, AriaComponent, SVGRenderer]);

const SYMBOLS = ['circle', 'rect', 'triangle', 'diamond', 'pin', 'arrow'];
const SIZE = { width: 560, height: 320 };

export function buildOption(type: 'line' | 'bar', data: QueryResult, label: string): echarts.EChartsCoreOption {
  const series = data.columns.slice(1);
  return {
    animation: false,
    // Decal patterns and the generated description keep series apart without colour (REQ-076).
    aria: {
      enabled: true,
      decal: { show: true },
      label: { description: label },
    },
    tooltip: { trigger: 'axis' },
    legend: { show: series.length > 1 },
    xAxis: {
      type: 'category',
      data: data.rows.map((r) => String(r[0])),
      name: data.columns[0],
    },
    yAxis: { type: 'value' },
    series: series.map((name, i) => ({
      name,
      type,
      symbol: SYMBOLS[i % SYMBOLS.length],
      data: data.rows.map((r) => r[i + 1]),
    })),
  };
}

export default function EChart({ type, data, label }: { type: 'line' | 'bar'; data: QueryResult; label: string }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const chart = echarts.init(el, undefined, { renderer: 'svg', ...SIZE });
    chart.setOption(buildOption(type, data, label));
    return () => chart.dispose();
  }, [type, data, label]);
  return <div ref={ref} role="img" aria-label={label} style={SIZE} />;
}
