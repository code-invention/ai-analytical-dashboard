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

// The parts of a chart that are not a series: the surface behind the marks, the track of a ranked bar,
// the wash under a single line and the band behind the hovered category.
export function chartSurfaces() {
  return {
    surface: token('--bg-surface'),
    track: token('--chart-track'),
    strong: token('--chart-1-strong'),
    areaFrom: token('--chart-area-from'),
    areaTo: token('--chart-area-to'),
    band: token('--chart-band'),
    pointer: token('--border-strong'),
  };
}

// Quiet chart rules (design system Chart): mono muted axis labels, hairline gridlines, legend above, tooltip as a small card.
export function chartTextStyle() {
  const fontFamily = token('--font-sans');
  const mono = token('--font-mono');
  const label = token('--text-secondary');
  const muted = token('--text-muted');
  const line = token('--border-default');
  const grid = token('--border-subtle');
  const surface = token('--bg-surface');
  const axis = {
    axisLabel: { color: muted, fontFamily: mono, fontSize: 11 },
    axisLine: { lineStyle: { color: line } },
    axisTick: { show: false },
    nameTextStyle: { color: muted, fontFamily: mono },
    splitLine: { lineStyle: { color: grid } },
  };
  return {
    textStyle: { color: label, fontFamily },
    xAxis: { ...axis, splitLine: { show: false } },
    yAxis: { ...axis, axisLine: { show: false } },
    legend: { textStyle: { color: label, fontFamily, fontSize: 12 } },
    // The name of a row in a ranked bar chart: body text, not an axis figure.
    rowLabel: { color: token('--text-primary'), fontFamily, fontSize: 13 },
    // The figure of a row in a ranked bar chart: a mono figure in the text colour, stronger than an axis label.
    rowValue: { color: token('--text-primary'), fontFamily: mono, fontSize: 12, fontWeight: 500 },
    // The total in the centre of a donut: the small KPI figure (text-metric-sm), with a caption line below it.
    centreValue: { color: token('--text-primary'), fontFamily, fontSize: 22, fontWeight: 600, lineHeight: 28 },
    centreLabel: { ...axis.axisLabel, lineHeight: 16 },
    tooltip: {
      backgroundColor: surface,
      borderColor: line,
      borderWidth: 1,
      textStyle: { color: label, fontFamily },
    },
  };
}
