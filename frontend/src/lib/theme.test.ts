import { afterEach, describe, expect, it } from 'vitest';
import { chartColors, chartTextStyle } from './theme';

const root = document.documentElement;

describe('theme', () => {
  afterEach(() => {
    root.style.setProperty('--chart-3', '#c2410c');
    root.style.setProperty('--font-sans', 'Inter');
  });

  it('[REQ-076] returns the six chart colours in token order', () => {
    expect(chartColors()).toEqual(['#375aec', '#0f766e', '#c2410c', '#6d28d9', '#be185d', '#6b6e76']);
  });

  it('[REQ-076] throws when a chart colour variable is empty', () => {
    root.style.setProperty('--chart-3', '');
    expect(() => chartColors()).toThrow('--chart-3');
  });

  it('[REQ-076] takes the chart text style from the font, text and border tokens', () => {
    const style = chartTextStyle();
    expect(style.textStyle.fontFamily).toContain('Inter');
    expect(style.textStyle.color).toBe('#4e5158');
    expect(style.xAxis.axisLine.lineStyle.color).toBe('#e0e1e4');
  });

  it('[REQ-076] throws when the font variable is empty', () => {
    root.style.setProperty('--font-sans', '');
    expect(() => chartTextStyle()).toThrow('--font-sans');
  });
});
