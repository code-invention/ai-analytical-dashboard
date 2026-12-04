// ECharts needs resolved colour values and cannot read CSS variables, so this module resolves the tokens from index.css (REQ-076).
const CHART_VARS = ['--chart-1', '--chart-2', '--chart-3', '--chart-4', '--chart-5', '--chart-6'] as const;

function token(name: string): string {
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  if (!value) throw new Error(`Theme token ${name} is empty: index.css is not loaded.`);
  return value;
}

export function chartColors(): string[] {
  return CHART_VARS.map(token);
}

// Quiet chart rules (design system Chart): mono muted axis labels, subtle gridlines, legend above, tooltip as a small card.
export function chartTextStyle() {
  const fontFamily = token('--font-sans');
  const mono = token('--font-mono');
  const label = token('--text-secondary');
  const muted = token('--text-muted');
  const line = token('--border-default');
  const grid = token('--border-subtle');
  const surface = token('--bg-surface');
  const axis = {
    axisLabel: { color: muted, fontFamily: mono },
    axisLine: { lineStyle: { color: line } },
    nameTextStyle: { color: muted, fontFamily: mono },
    splitLine: { lineStyle: { color: grid } },
  };
  return {
    textStyle: { color: label, fontFamily },
    xAxis: { ...axis, splitLine: { show: false } },
    yAxis: axis,
    legend: { textStyle: { color: label, fontFamily } },
    tooltip: {
      backgroundColor: surface,
      borderColor: line,
      borderWidth: 1,
      textStyle: { color: label, fontFamily },
    },
  };
}
