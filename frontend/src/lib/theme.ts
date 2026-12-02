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

export function chartTextStyle() {
  const fontFamily = token('--font-sans');
  const label = token('--text-secondary');
  const line = token('--border-default');
  const axis = { axisLabel: { color: label, fontFamily }, axisLine: { lineStyle: { color: line } }, nameTextStyle: { color: label, fontFamily } };
  return { textStyle: { color: label, fontFamily }, xAxis: axis, yAxis: axis, legend: { textStyle: { color: label, fontFamily } } };
}
