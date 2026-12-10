import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { WidgetSpec } from '@/generated/widget-spec';
import { BasicTable } from './BasicTable';
import { WidgetRenderer } from './WidgetRenderer';

const data = { columns: ['Person', 'Hours'], rows: [['Ada Example', 40]] };

// Design Artifact, Components, "Table": header 38px, mono 11px overline in text-muted; widget card title in the card heading style.
describe('design Artifact check, sprint-3 widget screens', () => {
  it('[REQ-076] a table header cell uses the overline token, the muted text and the 38px height', () => {
    render(<BasicTable data={data} caption="Bookings" />);
    const th = screen.getByRole('columnheader', { name: 'Person' });
    expect(th).toHaveClass('h-9.5', 'font-mono', 'text-overline', 'uppercase', 'text-text-muted');
    expect(th).not.toHaveClass('text-caption');
  });

  it('[REQ-076] the widget title uses the card heading token, not a raw font size', () => {
    const spec: WidgetSpec = { spec_version: 1, type: 'table', title: 'Recent bookings', query: { metric: 'sample' } };
    render(<WidgetRenderer spec={spec} data={data} />);
    const title = screen.getByRole('heading', { name: 'Recent bookings' });
    expect(title).toHaveClass('text-heading-3');
    expect(title).not.toHaveClass('text-lg');
  });
});
